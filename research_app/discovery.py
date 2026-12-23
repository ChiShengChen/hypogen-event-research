"""Bounded source discovery for opt-in event research."""
import hashlib
from datetime import date, datetime, time, timezone
from urllib.parse import urlsplit

from pydantic import Field

from .adapters import AdapterError
from .schema import Document, Nonempty, Schema

DISCOVERY_VERSION = 2


class Candidate(Schema):
    url: Nonempty
    published_on: date
    summary: Nonempty


class SearchPass(Schema):
    sources: list[Candidate] = Field(max_length=5)
    gaps: list[Nonempty] = Field(max_length=3)


class OpenCandidate(Candidate):
    published_on: date | None
    covers: Nonempty | None  # The reporting period or as-of date that a document without a publication date states.
    read: bool  # False when only its title, or a page that links to it, was seen.
    headline: Nonempty | None  # A fact that the title of an unread document itself states.


class OpenSearchPass(SearchPass):
    sources: list[OpenCandidate] = Field(max_length=5)


class TaiwanCompany(Schema):
    code: Nonempty
    name: Nonempty


class FirstSearchPass(OpenSearchPass):
    taiwan_companies: list[TaiwanCompany] = Field(max_length=4)  # Whose official figures ``tw_open_data`` looks up.


class AnswerSearchPass(OpenSearchPass):
    answer: Nonempty | None  # What the sources say to the question; None when they give nothing it asks for.
    complete: bool  # Whether that is everything the question asks for.


DATED = ("Include only authoritative primary sources with an explicit publication date shown in the "
         "official disclosure. Do not use crawl, file, updated or inferred dates. ")
UNDATED = ("Include only authoritative primary sources. Prefer one with an explicit publication date shown in the "
           "official disclosure, and never give a crawl, file, updated or inferred date. When an official document "
           "shows no publication date, such as an annual report or a statements page, still include it: set "
           "published_on to null and put in covers the reporting period or as-of date that the document itself "
           "states. Leave it out if it states neither. For a dated source set covers to null. ")
READING = ("A listing, news index or notice page that only links to a document is the way to it and not a source: open the "
           "linked file. If the file cannot be opened, look for the same figures in another official document. For every "
           "source set read to true only if you saw the text that its summary reports, on the page or file itself or in the "
           "excerpt the search returned. If a document would probably settle an open point but you could not read it, still "
           "list it with read false, and let its summary say only what it is and which period it covers. Never state or guess "
           "what an unread document says. If its title itself states a fact about the business, such as an amount, a completion "
           "year or a decision taken, put that fact in headline, in Traditional Chinese, as the title states it and with its "
           "date. A title that only names the subject, such as second quarter results or a notice regarding a large order, "
           "states none. Set headline to null then, and for every source you read. When the document's own address is unknown "
           "or outside the allowed domains, give the page that shows its title. ")
TAIWAN = ("In taiwan_companies list up to four companies whose shares trade in Taiwan, whether listed, over the counter or on "
          "the emerging board, and whose revenue or costs this event would change, the announcing company first, each with its "
          "four-digit stock code and its short Chinese name. A program looks up their monthly revenue and share count, so "
          "do not search for a code alone, and give only codes you saw or are sure of. Leave the list empty when there are none. ")
ANSWER = ("Answer from the document itself. " + READING + "Also list what you read that settles nothing but "
          "has figures the writer can measure the event against, such as the whole company's revenue, profit, cash or debt, "
          "or an earlier period, and put those figures in its summary. In answer give the figures and facts the question "
          "asks for that the read sources or a headline state, or that follow from their figures by simple arithmetic, with "
          "units and periods, and nothing else; the summaries must carry them too. What the question already says, a base for "
          "comparison alone, or a note that something was not found is no answer. Set answer to null when there is none, "
          "however closely the pages are related. Set complete to true only if everything the question asks for is there. ")
KNOWN = ("known_documents lists what an earlier search found, each with the start of a summary that seldom covers all of it. When "
         "one of them probably holds the answer, such as the latest quarterly or annual report of the company, open it again before "
         "you search, and summarize what it says about this question. ")
TITLE_ONLY = "〔只讀到標題〕"  # Opens the text of a document of which only the title was seen.


def source_key(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        return None
    return parts.hostname.lower().removeprefix("www."), parts.path.rstrip("/") or "/", parts.query


def _addresses(trace, *, opened):
    """``(shown, named)``: addresses the search tool returned something for, and all it named.

    An opened page that gave an error was not shown. Some versions of the tool report an opened
    address without any result; ``opened`` counts it as shown.
    """
    shown, named = set(), set()
    for item in trace:
        action, hits = item.get("action") or {}, item.get("results") or []
        if opened and not hits and action.get("type") == "open_page":
            hits = [{"url": action.get("url") or ""}]
        for hit in hits:
            if key := source_key(hit.get("url") or ""):
                named.add(key)
                if not hit.get("error"):
                    shown.add(key)
    return shown, named


def collect(event, adapter, *, question=None, unanswered=(), known=(), parent_evidence=(),
            supply_focus=None, live_now=False, linkages=True, keep_partial=False, undated=False):
    """Run the search rounds and admit sources through the domain, URL and date gates.

    ``live_now`` moves the cutoff to the moment each result is retrieved. Without it a cutoff
    set at input time excludes everything found afterwards. ``linkages=False`` keeps the plain
    follow-up instruction even for engines that support business linkages. ``keep_partial``
    keeps sources already admitted when a later round fails. ``undated`` also admits official
    documents that show no publication date but state the period they cover. Nothing proves when
    those became public, so an earlier cutoff may not use them.

    An ``undated`` search also separates what was read from what is only known to exist: a listing
    page or a file that would not open goes to ``unread`` in the round's log. It is evidence only for
    a fact that its title states, and its text then opens with ``TITLE_ONLY``. For a ``question`` the
    log also has ``answer``, what the admitted documents say to it, and ``complete``; ``known`` are rows of
    ``{"url", "summary"}`` that the searcher may open again. Without a question the log has
    ``taiwan_companies``, the Taiwanese companies that the event concerns.
    """
    if live_now and event.search_mode != "live":
        raise ValueError("浮動截止時間僅限公開即時事件")
    if undated and not live_now:
        raise ValueError("沒有發布日期的文件僅限公開即時事件")
    if not callable(getattr(adapter, "search", None)):
        raise AdapterError("自動搜尋需要 RESEARCH_MODE=codex")
    context = {
        "event": event.event_text, "target": event.research_target,
        "horizon": event.research_horizon,
        "as_of": event.as_of.isoformat(), "allowed_domains": event.search_domains,
    }
    cutoff = event.as_of.astimezone(timezone.utc)
    domains = tuple(domain.lower().removeprefix("www.") for domain in event.search_domains)

    def allowed(key):
        return key is not None and any(key[0] == domain or key[0].endswith("." + domain) for domain in domains)

    sources = []
    log = []
    seen = {key for doc in event.documents if (key := source_key(doc.source))}
    used_ids = {doc.id for doc in event.documents}
    seen.update(key for item in parent_evidence if (key := source_key(item["source"])))
    used_ids.update(item["document_id"] for item in parent_evidence)
    shared = (
        "Use native web search. Search the allowed official domains only and use at most two search "
        "queries and two page opens per round. Cite the exact HTTPS URLs returned by the tool. "
        + (UNDATED if undated else DATED) + "Prefer documents "
        "public on or before the cutoff date. Summarize in Traditional Chinese, including any "
        "disclosed public metrics and their periods; avoid verbatim copying. "
    )
    tasks = [
        ("initial", "Find the issuer's original release or filing, the disclosed figures and relevant outlook. "
                    "List missing publication timing, corrections or public follow-up indicators as gaps."),
        ("follow_up", "Search specifically for a separate early release, timing clarification, correction "
                      "or supplemental notice. If none exists, check the most important unresolved gap, "
                      "such as a comparable publicly disclosed indicator from the issuer. Find distinct "
                      "documents; do not repeat already accepted URLs."),
        ("supply_chain", "Search proactively for named upstream suppliers and constrained inputs, named "
                         "downstream customers or end-market proxies, and competing firms or alternative "
                         "suppliers, even though the input did not ask about supply chain. Prefer dated issuer "
                         "disclosures or annual reports with actual counterparty names and specific products. "
                         "Where available report the direction of the link, concentration or operational "
                         "dependence, timing, relevant publicly disclosed metrics, and a listing venue "
                         "and ticker only when the primary disclosure explicitly identifies them. Distinguish a peer "
                         "from a qualified substitute, and general relationships from event exposure. "
                         "Search separately for the upstream, downstream and alternatives angles. Use up to "
                         "three search queries and three page opens in this round."),
    ]
    linkage = linkages and getattr(adapter, "supports_business_linkages", False) and question is None
    intake = {}
    if linkage:
        name, task = tasks[1]
        tasks[1] = (name, task + " If timing or corrections are already addressed, use this round to look "
                               "for another named business, product or channel and a disclosed operating link "
                               "such as shared resources, capacity, distribution or purchasing. Prefer a public "
                               "metric that can distinguish the link from unrelated segment performance. You "
                               "may reopen an intake disclosure if its supplied summaries omit a relevant "
                               "original passage. When using the same URL return only the additional operating "
                               "information with its original publication date.")
        for doc in event.documents:
            if doc.kind == "disclosure" and not doc.synthetic and max(doc.published_at, doc.obtained_at) <= cutoff:
                key = source_key(doc.source)
                if key is not None:
                    intake[key] = doc
    if question is not None:
        context.update({
            "question": question, "unanswered_gaps": list(unanswered),
            "existing_urls": sorted({item["source"] for item in parent_evidence if allowed(source_key(item["source"]))}),
            **({"known_documents": listed} if (listed := [row for row in known if allowed(source_key(row["url"]))]) else {}),
        })
        tasks = [("question_follow_up",
                  "Find a new primary source that directly resolves the explicit research question or "
                  "one of its unresolved gaps. Look for archived investor calendars, prior releases, "
                  "and contemporaneous attachments when the question is about a scheduled date. "
                  + ("" if undated else
                     "For a document with no cover date, use the issuer's dated publication announcement "
                     "that links to that exact document and search both URLs. Mention that provenance "
                     "in the summary. ")
                  + "Do not use hindsight or later results to answer an earlier cutoff.")]
        if getattr(adapter, "supports_business_linkages", False):
            name, task = tasks[0]
            tasks[0] = (name, task + " If the gap is about a linked business, find evidence for the precise "
                                     "transfer, affected operation, public metric, or competing explanation.")
    if supply_focus is not None:
        if question is not None or event.search_mode != "live":
            raise ValueError("V20 補查僅限公開即時事件")
        tasks = [("supply_gap", "Only investigate this single operating question. Find a dated primary "
                   "source for the same product and period. Never infer a contract, bottleneck or order "
                   "transfer from a peer comparison. Return no sources if the gap cannot be addressed.")]
        context["operating_question"] = supply_focus
        context["existing_urls"] = sorted(d.source for d in event.documents
                                          if allowed(source_key(d.source)))
    elif event.industry and question is None:
        from .industry import SEARCH

        tasks.append(("industry_checks", SEARCH))
    if undated:
        tasks = [(name, f"{task} {READING + TAIWAN if question is None else ANSWER + KNOWN * ('known_documents' in context)}") for name, task in tasks]
    gaps = []
    supplemented = set()
    for stage, task in tasks:
        instruction = shared if stage != "supply_chain" else shared.replace(
            "at most two search queries and two page opens per round", "at most three search queries and three page opens per round"
        )
        if undated:  # A listing page takes one of the opens.
            instruction = instruction.replace("two page opens per round", "three page opens per round")
        previous_summaries = []
        if stage == "follow_up" and linkage:
            previous_summaries.extend([text[:650] for doc in intake.values()
                                       for text in doc.paragraphs.values()][:8])
        if stage in {"supply_chain", "industry_checks"} or (stage == "follow_up" and linkage):
            previous_summaries.extend(doc.paragraphs["summary"] for doc in sources)
        if stage == "industry_checks":
            # Only use sources already admitted by the domain and time gates.
            from .industry import discover, probe
            from .research import build_context

            partial = event.model_copy(update={"documents": event.documents + sources})
            graph = discover(build_context(partial))
            context["industry_checks"] = [
                dict(label=row["label"], path=row["path"], basis=row["basis"], product=row["product"],
                     question=probe(row)["question"], cross_check=row["cross_check"])
                for row in graph["routes"][:6]
            ]
        search_context = {
            **context, "prior_gaps": gaps, "accepted_urls": [doc.source for doc in sources],
            "previous_public_summaries": previous_summaries,
            **({"intake_disclosure_urls": [doc.source for key, doc in intake.items() if allowed(key)][:8]}
               if stage == "follow_up" and linkage else {}),
        }
        try:
            form = SearchPass if not undated else FirstSearchPass if question is None else AnswerSearchPass
            result, trace = adapter.search(form, instruction + task, search_context)
        except AdapterError:
            if keep_partial and sources:
                log.append(dict(stage=stage, status="failed", web_actions=0, accepted=0, accepted_evidence_ids=[]))
                break
            if stage != "industry_checks":
                raise
            # This supplementary round must not discard earlier admitted sources.
            log.append(dict(stage=stage, status="failed", web_actions=0, accepted=0, accepted_evidence_ids=[]))
            continue
        retrieved_at = datetime.now(timezone.utc)
        observed, named = _addresses(trace, opened=undated)
        counts = {"accepted": 0, "duplicate": 0, "unverified_url": 0, "after_cutoff": 0, **({"undated": 0} if undated else {})}
        accepted_ids, unread = [], []
        for candidate in result.sources:
            key, read = source_key(candidate.url), getattr(candidate, "read", True)
            if key not in (observed if read else named) or not allowed(key):
                counts["unverified_url"] += 1
                continue
            summary, replay = candidate.summary, event.search_mode == "historical_replay"
            if not read:
                unread.append({"url": candidate.url, "what": summary + f"　標題稱：{candidate.headline}" * bool(candidate.headline)})
                if not candidate.headline:
                    continue
                summary = TITLE_ONLY + candidate.headline
            original = intake.get(key) if stage == "follow_up" and linkage else None
            supplement = (original is not None and key not in supplemented
                          and candidate.published_on == original.published_at.date()
                          and candidate.summary not in original.paragraphs.values())
            if candidate.published_on is None and candidate.covers:
                summary = f"〔文件未標示發布日期，內容期間：{candidate.covers}〕{summary}"
            # An annual report or a news list: one summary seldom covers all of it, so another may add to it.
            again = (candidate.published_on is None or not read) and all(summary != doc.paragraphs["summary"] for doc in sources)
            if key in seen and not supplement and not again:
                counts["duplicate"] += 1
                continue
            if candidate.published_on is None:
                if not candidate.covers:
                    counts["undated"] += 1  # Neither a date nor a period: nobody can tell how old it is.
                    continue
                obtained = published = retrieved_at
            else:
                # A date-only disclosure is considered available at the end of its UTC calendar date.
                day_end = datetime.combine(candidate.published_on, time(23, 59, 59), timezone.utc)
                obtained = day_end if replay else retrieved_at
                published = day_end if replay else min(day_end, retrieved_at)
                deadline = retrieved_at if live_now else cutoff
                if obtained > deadline or candidate.published_on > retrieved_at.date():
                    counts["after_cutoff"] += 1
                    continue
            doc_id = "web-" + hashlib.sha256(candidate.url.encode()).hexdigest()[:16]
            while doc_id in used_ids:
                doc_id += "-web"
            sources.append(Document(
                id=doc_id, source=candidate.url, kind="disclosure", text_format="summary",
                availability_basis="search_undated" if candidate.published_on is None else "replay_day_end" if replay else "search_observed",
                published_at=published, obtained_at=obtained, paragraphs={"summary": summary},
            ))
            seen.add(key)
            if supplement:
                supplemented.add(key)
            used_ids.add(doc_id)
            accepted_ids.append(f"{doc_id}:summary")
            counts["accepted"] += 1
        gaps = result.gaps
        log.append({"stage": stage, "web_actions": len(trace), **counts, "accepted_evidence_ids": accepted_ids,
                    **({"unread": unread} if undated else {}),
                    **({} if not undated else {"answer": result.answer, "complete": result.complete} if question is not None else
                       {"taiwan_companies": [row.model_dump() for row in result.taiwan_companies]})})
    return sources, {"version": DISCOVERY_VERSION, "mode": event.search_mode, "rounds": log}
