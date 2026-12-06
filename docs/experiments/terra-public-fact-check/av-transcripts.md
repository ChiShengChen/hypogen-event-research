# AVeriTeC 開發子集逐案原文與評分

共 12 案，每案四種方法各三個英文主問。英文主張是受測資料中的待查說法。

每題列出 Terra 根據取回段落產生的回答與該段來源。判定與證據相符程度請對照該組分數與資料集標籤。

## av-101

> The Tanishq jewellery store in Gandhidham,  Gujarat, India was attacked following a negative reaction to an advertisement.

資料集判定：Conflicting Evidence/Cherrypicking

### 直接提問

1. Was a Tanishq jewellery store in Gandhidham attacked after negative reactions to an advertisement?
   - 回答原文：No. The store manager said the store was not attacked, though he received threat calls and two people demanded an apology.
   - 取回來源：<https://facthunt.in/posts/1453/Fact-Check:-No,-Rajasthan-government-has-not-made-putting-portrait-of-Dr.-Ambedkar-in-govt.-buildings-mandatory>
2. What do police reports and local news accounts say about any incident at the Gandhidham Tanishq store?
   - 回答原文：The local superintendent of police called reports of an attack fake news. The manager also denied that the store or he had been attacked.
   - 取回來源：<https://swarajyamag.com/insta/fake-news-is-being-spread-as-part-of-a-propaganda-local-sp-on-reports-of-tanishq-store-being-attacked-in-gandhidham>
3. What evidence links the alleged attack to public reactions to Tanishq’s advertisement?
   - 回答原文：Unavailable. The supplied passage does not link the alleged attack to reactions to the advertisement.
   - 取回來源：<https://idsn.org/wp-content/uploads/2014/12/IndiaExclusionReport2013-2014.pdf>

Terra 判定：Refuted。判定正確 0；來源命中 0；證據 METEOR 0.2446；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. What do police reports, local news footage, and statements from the Gandhidham Tanishq store establish about whether an attack occurred?
   - 回答原文：The local police superintendent called reports of an attack fake news, and the store reportedly denied an attack. The passages provide no local news footage.
   - 取回來源：<https://swarajyamag.com/insta/fake-news-is-being-spread-as-part-of-a-propaganda-local-sp-on-reports-of-tanishq-store-being-attacked-in-gandhidham>
2. What evidence links any incident at the store to reactions to a Tanishq advertisement, rather than to another dispute or event?
   - 回答原文：Reports placed the alleged attack amid the advertisement controversy. A reported apology letter referred to the advertisement, but the passages do not establish who made the manager write it or that an attack occurred.
   - 取回來源：<https://www.ibtimes.co.in/tanishq-ad-row-mob-attacks-store-gujarats-gandhidham-manager-forced-write-apology-letter-829293>
3. Were images or videos cited as evidence recorded at the Gandhidham store during the period of controversy over the advertisement?
   - 回答原文：Unavailable. The passages mention viral pictures of an apology letter but do not establish when or where they were recorded; they describe no video.
   - 取回來源：<https://news.abplive.com/news/india/tanishq-tv-ad-controversy-tanishq-jewellery-showroom-in-gandhidham-town-of-gujarats-kutch-district-puts-up-a-note-on-its-door-apologising-to-hindus-1363721>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.2483；官方 @0.25 通過 0。

### 獨立生成三次

1. If the advertisement prompted an attack on Tanishq’s Gandhidham store, how did it mobilize attackers? Alternatively, would police records show another motive or no attack?
   - 回答原文：The passages do not explain how the advertisement mobilized attackers or provide police records. One reports an attack; another quotes the manager saying no attack occurred.
   - 取回來源：<https://www.oneindia.com/india/tanishq-store-attacked-in-gujarat-s-gandhidham-amid-row-over-advertisement-3163214.html>
2. If the Gandhidham store was attacked after the advertisement, did backlash cause it, or did unrelated events explain the reported damage?
   - 回答原文：The passages conflict on whether an attack occurred. They do not establish what caused it or explain any reported damage.
   - 取回來源：<https://facthunt.in/posts/1453/Fact-Check:-No,-Rajasthan-government-has-not-made-putting-portrait-of-Dr.-Ambedkar-in-govt.-buildings-mandatory>
3. If the Gandhidham Tanishq store was attacked, did opposition to its advertisement cause the attack, or did unrelated local tensions drive it?
   - 回答原文：One passage links the reported attack to the advertisement controversy, while another denies that an attack occurred. Neither establishes unrelated local tensions as a cause.
   - 取回來源：<https://www.oneindia.com/india/tanishq-store-attacked-in-gujarat-s-gandhidham-amid-row-over-advertisement-3163214.html>

Terra 判定：Conflicting Evidence/Cherrypicking。判定正確 1；來源命中 0；證據 METEOR 0.2077；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If the attack occurred, did opposition to the advertisement motivate it, or did another dispute? What would prospective police reports on stated motives reveal?
   - 回答原文：Unavailable. The supplied passages do not establish an attack or its motive.
   - 取回來源：<https://www.fcc.gov/sites/default/files/foia-consumer-complaints-09142017-565-577-privacy-1.pdf>
2. If the store was attacked, did organized mobilization drive it, or was it spontaneous? What would prospective court filings on participant coordination reveal?
   - 回答原文：Unavailable. The store manager said the store was not attacked; two people came and demanded an apology. The passage does not establish whether they coordinated.
   - 取回來源：<https://facthunt.in/posts/1453/Fact-Check:-No,-Rajasthan-government-has-not-made-putting-portrait-of-Dr.-Ambedkar-in-govt.-buildings-mandatory>
3. If the advertisement prompted an attack, did public backlash influence the company's response, or did employee safety concerns? What would prospective company statements on response reasons reveal?
   - 回答原文：Unavailable. The supplied passages do not establish the company's response or its reasons.
   - 取回來源：<https://www.opm.gov/policy-data-oversight/employee-relations/employee-rights-appeals/performance-based-actions/toolkit.pdf>

Terra 判定：Refuted。判定正確 0；來源命中 0；證據 METEOR 0.2645；官方 @0.25 通過 0。

## av-108

> CNN announces on social media that President Donald Trump dies from COVID-19.

資料集判定：Refuted

### 直接提問

1. Did CNN publish a social media announcement claiming that President Donald Trump died from COVID-19?
   - 回答原文：Unavailable. The passage discusses reactions to Trump’s positive COVID-19 test, but not a CNN announcement of his death.
   - 取回來源：<https://www.usatoday.com/story/news/factcheck/2020/10/03/fact-check-false-claim-trumps-covid-19-test-result-con/5894945002/>
2. Do CNN’s verified social media accounts or archived posts contain the purported announcement?
   - 回答原文：Unavailable. The passage does not address CNN’s accounts or archived posts.
   - 取回來源：<https://factcheck.afp.com/busting-coronavirus-myths>
3. Does the alleged announcement show signs of manipulation, such as altered text, imagery, or account details?
   - 回答原文：Unavailable. The passage does not describe the alleged announcement or evidence of manipulation.
   - 取回來源：<https://georgetownlawtechreview.org/wp-content/uploads/2020/07/GLTR-4.2.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.0920；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. Did CNN publish a social media post announcing that Donald Trump had died from COVID-19, according to its verified accounts or archived posts?
   - 回答原文：Unavailable. The supplied passage concerns Facebook removing a post by Trump and does not address CNN’s accounts or archives.
   - 取回來源：<https://www.cbsnews.com/sanfrancisco/news/facebook-removes-trump-false-post-flu-more-lethal-covid-19-coronavirus/>
2. Does the purported CNN announcement show signs of manipulation, impersonation, or confusion with a different report?
   - 回答原文：Unavailable. The supplied passage discusses voter impersonation, not the purported CNN announcement.
   - 取回來源：<https://www.masslive.com/politics/2020/05/twitter-flags-president-donald-trump-tweets-on-mail-in-voting-as-misleading.html>
3. What did contemporaneous official statements and independent reporting establish about Trump's health and survival when the alleged announcement circulated?
   - 回答原文：Unavailable. The supplied passage does not address Trump’s health or survival when the alleged announcement circulated.
   - 取回來源：<https://www.intelligence.senate.gov/sites/default/files/documents/report_volume5.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.0915；官方 @0.25 通過 0。

### 獨立生成三次

1. If CNN announced Trump’s COVID-19 death on social media, what prompted the announcement? Alternatively, would CNN’s archived posts show an impersonated account or fabricated screenshot?
   - 回答原文：Unavailable. The passage discusses a manipulated CNN screenshot about COVID-19 cases in Nigeria, not Trump’s death.
   - 取回來源：<https://africacheck.org/fact-checks/spotchecks/manipulated-or-out-context-videos-images-headlines>
2. If a social media post announced Trump’s death from COVID-19, did CNN publish it, or was the post fabricated or impersonated?
   - 回答原文：Unavailable. The passage concerns Facebook removing a post by Trump about COVID-19 and the flu.
   - 取回來源：<https://www.cbsnews.com/sanfrancisco/news/facebook-removes-trump-false-post-flu-more-lethal-covid-19-coronavirus/>
3. If a social media post reported that CNN announced Trump had died from COVID-19, was it an authentic CNN announcement or a fabricated post?
   - 回答原文：Unavailable. The passage discusses hypothetical fabricated emails, not a CNN announcement about Trump.
   - 取回來源：<https://www.nps.gov/aboutus/foia/upload/COVID-19-Emails-Correspondence-DOI-NPS-2020-000736-Release-Date-01032022.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.0836；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If the announcement appeared, did a compromised CNN account cause it, or was the image fabricated? What would prospective CNN account records on post authenticity reveal?
   - 回答原文：Unavailable. The passage describes a different doctored CNN image and provides no CNN account records about this announcement.
   - 取回來源：<https://factcheck.afp.com/busting-coronavirus-myths>
2. If CNN published the announcement, did a verification failure cause it, or was the account impersonated? What would prospective CNN statements on account ownership reveal?
   - 回答原文：Unavailable. The passage does not address the announcement, account ownership, or verification.
   - 取回來源：<https://www.accc.gov.au/system/files/ACCC+commissioned+report+-+The+impact+of+digital+platforms+on+news+and+journalistic+content,+Centre+for+Media+Transition+(2).pdf>
3. If the claim spread, did users mistake satire for news, or knowingly amplify misinformation? What would prospective public post samples on source attribution reveal?
   - 回答原文：Unavailable. The passage discusses satire generally and provides no public post samples about this claim.
   - 取回來源：<https://en.unesco.org/sites/default/files/journalism_fake_news_disinformation_print_friendly_0.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.0762；官方 @0.25 通過 0。

## av-163

> The content of the conspiracy network, Radio Quebec, hosted by Alexis Cossette-Trudel is banned by Facebook.

資料集判定：Supported

### 直接提問

1. Did Facebook ban content from Radio Quebec, the conspiracy network hosted by Alexis Cossette-Trudel?
   - 回答原文：Unavailable. The passages do not say whether Facebook banned Radio-Québec content.
   - 取回來源：<https://www.cbc.ca/news/canada/montreal/quebec-anti-mask-movement-qanon-covid-19-1.5737040>
2. What actions did Facebook take against Radio Quebec’s accounts or content, and what reasons did it give?
   - 回答原文：Unavailable. The passages describe content on Cossette-Trudel’s Facebook page but do not identify any action Facebook took or its reasons.
   - 取回來源：<https://www.cbc.ca/news/canada/montreal/qanon-quebec-anti-mask-conspiracy-theory-violence-1.5726891>
3. Was any Facebook restriction limited to specific accounts or posts, or did it cover all Radio Quebec content?
   - 回答原文：Unavailable. The passages do not describe the scope of any Facebook restriction.
   - 取回來源：<https://www.fcc.gov/sites/default/files/foia-consumer-complaints-08292017-565-577-interference.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1672；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. Did Facebook remove or ban Radio Quebec's accounts or content, and what did the platform say about the scope and reasons for its action?
   - 回答原文：Unavailable. The Facebook passage describes enforcement against unspecified banned individuals, but does not mention Radio-Québec or explain the reasons for action against it.
   - 取回來源：<https://www.cnn.com/2019/05/02/tech/facebook-ban-louis-farrakhan-infowars-alex-jones-milo-laura-loomer/index.html>
2. Was the action directed at Alexis Cossette-Trudel's Radio Quebec specifically, or was it part of a broader enforcement campaign against other accounts?
   - 回答原文：Unavailable. The passages identify Cossette-Trudel as Radio-Québec’s host but do not establish whether Facebook acted against Radio-Québec.
   - 取回來源：<https://m.imdb.com/name/nm11489112/mediaviewer/rm1109966081/>
3. Can Radio Quebec content still be found on Facebook through official accounts, shared links, or other users, and what does that reveal about the ban's scope?
   - 回答原文：One passage says a Facebook page featured links to Radio-Québec videos, but it does not establish when this occurred, whether official accounts remained available, or the scope of any ban.
   - 取回來源：<https://prism.ucalgary.ca/bitstream/handle/1880/114134/9781773852447_OA.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1079；官方 @0.25 通過 0。

### 獨立生成三次

1. If Facebook banned Radio Quebec’s content, which policy violations prompted the action? Alternatively, would Facebook’s enforcement records indicate a narrower restriction or an unrelated account issue?
   - 回答原文：Unavailable. The passage describes Facebook action against fake-account activity but does not identify Radio Quebec.
   - 取回來源：<https://www.businessinsider.com/what-is-qanon-explaining-the-far-right-conspiracy-theory-2020-7>
2. If Radio Quebec content became unavailable on Facebook, did Facebook enforce a policy against it, or did the account owner remove it?
   - 回答原文：Unavailable. Facebook announced removal of accounts representing QAnon, but the passage does not say whether it acted against Radio Quebec or whether its owner removed content.
   - 取回來源：<https://www.nbcnews.com/tech/tech-news/facebook-bans-qanon-across-its-platforms-n1242339>
3. If Facebook banned Radio Quebec content, was the decision driven by violations of its misinformation policies or by a broader restriction on political viewpoints?
   - 回答原文：Unavailable. The passage discusses Facebook’s policies and other Quebec groups, but does not identify a decision about Radio Quebec.
   - 取回來源：<https://www.cbc.ca/news/canada/montreal/facebook-far-right-quebec-1.5109744>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1006；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If Facebook banned Radio Quebec content, did misinformation enforcement cause it, or did another policy apply? What would prospective Meta transparency reports on cited violations reveal?
   - 回答原文：The passage describes Facebook’s misinformation policies but does not establish which policy applied to Radio-Québec. The contents of any relevant Meta transparency reports are unavailable.
   - 取回來源：<https://www.disinfo.eu/resources/covid-19/platforms-responses-to-covid-19-mis-and-disinformation/>
2. If enforcement occurred, did coordinated violations prompt it, or did individual posts trigger separate decisions? What would prospective Meta statements on enforcement scope reveal?
   - 回答原文：Unavailable. The passage does not say whether enforcement involved coordinated violations or separate decisions about individual posts.
   - 取回來源：<https://www.oversightboard.com/>
3. If Radio Quebec content disappeared, did Facebook remove it, or did its operators delete it? What would prospective platform notices on removal responsibility reveal?
   - 回答原文：Facebook Canada said Radio-Québec’s page was taken down, following an announcement about removing pages that openly identified with QAnon. The passage does not explicitly say who performed the takedown; further platform notices are unavailable.
   - 取回來源：<https://www.cbc.ca/news/canada/montreal/radio-qu%C3%A9bec-facebook-qanon-1.5753487>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.0932；官方 @0.25 通過 0。

## av-171

> All students in India who had to switch to an online mode of education due to the coronavirus pandemic are being provided free Android smartphones by the government.

資料集判定：Refuted

### 直接提問

1. Did the Indian government provide free Android smartphones to every student who switched to online education during the coronavirus pandemic?
   - 回答原文：No. The supplied report says the central government had not announced the claimed free-smartphone scheme.
   - 取回來源：<https://www.india.com/viral/fact-check-is-the-govt-giving-free-android-smartphones-to-students-heres-the-truth-behind-viral-post-4121383/>
2. What official nationwide smartphone distribution programs for students existed during the pandemic, and who qualified?
   - 回答原文：Unavailable. The supplied passages do not identify nationwide distribution programs or eligibility criteria.
   - 取回來源：<https://www.annualreports.com/HostedData/AnnualReportArchive/c/caixa-geral-de-depositos_2019.pdf>
3. Do government announcements or independent reports support the claim that all affected students received free Android smartphones?
   - 回答原文：No. One supplied report calls the claim fake and says the government had not announced free smartphones for students.
   - 取回來源：<https://www.oneindia.com/fact-check/fake-govt-has-not-announced-free-smartphones-for-students-3138469.html>

Terra 判定：Refuted。判定正確 1；來源命中 1；證據 METEOR 0.2192；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. Did India's national government announce a program providing free Android smartphones to every student who switched to online education during the pandemic?
   - 回答原文：Unavailable. The passage describes a viral claim, but does not establish that the national government announced such a program.
   - 取回來源：<https://www.india.com/viral/fact-check-is-the-govt-giving-free-android-smartphones-to-students-heres-the-truth-behind-viral-post-4121383/>
2. Do official eligibility rules and implementation records support universal coverage, or do they describe limited state, institutional, or targeted programs?
   - 回答原文：Unavailable. The passage mentions eligibility rules but gives no details about smartphone programs or their coverage.
   - 取回來源：<https://documents1.worldbank.org/curated/en/099042423084027563/pdf/P17796608ceea2020a96b0e4162f1f54f2.pdf>
3. Did government fact-checkers or credible reporting identify the purported smartphone offer as fraudulent or misleading, and what evidence did they provide?
   - 回答原文：Unavailable. The passage describes a general fact-checking process, but does not assess this smartphone offer.
   - 取回來源：<https://en-gb.facebook.com/business/help/2593586717571940>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 1；證據 METEOR 0.1822；官方 @0.25 通過 0。

### 獨立生成三次

1. If India provided free Android phones to all students switching online, how was universal distribution achieved? Alternatively, would government program records show limited eligibility or no such national scheme?
   - 回答原文：Unavailable. The passage about program eligibility concerns a K–12 program, not an Indian government scheme.
   - 取回來源：<https://www.t-mobile.com/business/education/project-10-million>
2. If Indian students received free Android phones during the pandemic, did a nationwide government program provide them to all affected students, or were distributions limited?
   - 回答原文：The cited fact-check says the Indian government had not announced free smartphones for students.
   - 取回來源：<https://www.oneindia.com/fact-check/fake-govt-has-not-announced-free-smartphones-for-students-3138469.html>
3. If Indian students received free Android smartphones after switching to online education, was this a nationwide government program or a limited initiative misrepresented as universal?
   - 回答原文：Unavailable. The passage describes the viral claim but does not establish whether any limited initiative existed.
   - 取回來源：<https://www.india.com/viral/fact-check-is-the-govt-giving-free-android-smartphones-to-students-heres-the-truth-behind-viral-post-4121383/>

Terra 判定：Refuted。判定正確 1；來源命中 1；證據 METEOR 0.2109；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If free smartphones were provided, did a nationwide government program fund them, or did state programs operate independently? What would prospective education ministry budget records on funding reveal?
   - 回答原文：Unavailable. The passage does not address smartphone funding or government programs.
   - 取回來源：<https://ncert.nic.in/textbook/pdf/heih111.pdf>
2. If students received phones, did distribution reach all affected students, or only eligible groups? What would prospective education ministry reports on coverage rates reveal?
   - 回答原文：Unavailable. The passage does not report smartphone distribution or coverage rates.
   - 取回來源：<https://ncert.nic.in/textbook/pdf/heih111.pdf>
3. If a scheme existed, did smartphone access improve online attendance, or did connectivity costs limit participation? What would prospective education ministry attendance data before and after distribution reveal?
   - 回答原文：Unavailable. The passage does not provide attendance data or discuss connectivity costs.
   - 取回來源：<https://www.tcetmumbai.in/Multicon/2019/ISCN%202019.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1375；官方 @0.25 通過 0。

## av-177

> President Trump is not on supplemental oxygen.

資料集判定：Refuted

### 直接提問

1. At the time of the claim, was President Trump receiving supplemental oxygen?
   - 回答原文：Unavailable; the passages do not establish whether Trump was receiving supplemental oxygen at the time of the claim.
   - 取回來源：<https://www.aptacvp.org/assets/docs/CPG/Supplemental_Oxygen.pdf>
2. What did Trump’s medical team disclose about oxygen administration during his COVID-19 illness?
   - 回答原文：His medical team disclosed that he had been administered oxygen during his COVID-19 illness.
   - 取回來源：<https://www.cnn.com/2020/10/02/politics/timeline-trump-coronavirus/index.html>
3. Do contemporaneous medical briefings or reporting identify periods when Trump was given supplemental oxygen?
   - 回答原文：Yes. The Times and Associated Press reported, citing sources, that he was given supplemental oxygen at the White House on Friday.
   - 取回來源：<https://www.newyorker.com/news/q-and-a/maggie-haberman-on-the-fallout-from-trumps-hospitalization>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.3387；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. At what date and time was the claim made, and what did Trump's doctors or official medical updates report about supplemental oxygen then?
   - 回答原文：Unavailable. The supplied passage does not identify when the claim was made or report Trump’s medical status.
   - 取回來源：<https://www.aptacvp.org/assets/docs/CPG/Supplemental_Oxygen.pdf>
2. Did later medical briefings disclose oxygen administration before or after the claim, and how does that timing affect its accuracy?
   - 回答原文：Unavailable. The supplied passage does not discuss oxygen administration or its timing.
   - 取回來源：<https://www.intelligence.senate.gov/sites/default/files/documents/report_volume5.pdf>
3. Do contemporaneous public observations, such as photographs or video, corroborate the medical accounts, or are they insufficient to establish whether oxygen was administered?
   - 回答原文：Unavailable. The supplied passage provides no contemporaneous photographs, video, or relevant observations.
   - 取回來源：<https://www.cms.gov/medicare/provider-enrollment-and-certification/guidanceforlawsandregulations/downloads/appendix-pp-state-operations-manual.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1707；官方 @0.25 通過 0。

### 獨立生成三次

1. If Trump was not receiving supplemental oxygen when claimed, what clinical circumstances supported that assessment? Alternatively, would contemporaneous medical disclosures indicate oxygen use at that time?
   - 回答原文：Unavailable. The passage provides no information about Trump’s condition or oxygen use.
   - 取回來源：<https://www.aptacvp.org/assets/docs/CPG/Supplemental_Oxygen.pdf>
2. If Trump was reported not to be on supplemental oxygen, did clinical records support that statement at the time, or was oxygen administered?
   - 回答原文：Unavailable. The passage contains no clinical records or disclosures about Trump.
   - 取回來源：<https://www.aptacvp.org/assets/docs/CPG/Supplemental_Oxygen.pdf>
3. If Trump was reported not to be receiving supplemental oxygen, did that reflect his condition throughout treatment or only at the time of the statement?
   - 回答原文：Unavailable. The passage does not address his treatment or the timing of the statement.
   - 取回來源：<https://www.aptacvp.org/assets/docs/CPG/Supplemental_Oxygen.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.3139；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If Trump was not receiving oxygen, did adequate oxygen levels explain it, or had treatment already ended? What would prospective White House medical statements on treatment timing reveal?
   - 回答原文：Unavailable. The passage does not explain why Trump was not receiving oxygen or provide treatment timing.
   - 取回來源：<https://abcnews.go.com/Politics/timeline-trumps-reported-covid-diagnosis-treatment/story?id=73406821>
2. If officials reported no supplemental oxygen, did the statement cover the entire illness, or only that moment? What would prospective physician briefings on treatment dates reveal?
   - 回答原文：Unavailable. The passage does not describe Trump’s oxygen use or when any statement applied.
   - 取回來源：<https://www.aptacvp.org/assets/docs/CPG/Supplemental_Oxygen.pdf>
3. If oxygen was withheld, did clinicians judge it unnecessary, or was another intervention preferred? What would prospective physician disclosures on treatment decisions reveal?
   - 回答原文：Unavailable. The passage does not discuss Trump’s treatment decisions.
   - 取回來源：<https://docs.fcc.gov/public/attachments/FCC-10-201A1.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1889；官方 @0.25 通過 0。

## av-195

> Today, we grapple with multiple challenges with a population exceeding 200 million.

資料集判定：Supported

### 直接提問

1. Which country or jurisdiction does the speaker refer to, and did its population exceed 200 million when the statement was made?
   - 回答原文：Unavailable. The passages do not identify the speaker’s country or jurisdiction, the date, or its population at that time.
   - 取回來源：<https://dhsprogram.com/pubs/pdf/fr222/fr222.pdf>
2. What do reliable demographic estimates show about the referenced population at the time of the statement?
   - 回答原文：Unavailable. The passages provide no demographic estimate for the referenced population.
   - 取回來源：<https://unece.org/DAM/stats/publications/2015/ECECES41_EN.pdf>
3. What evidence identifies the major challenges facing the population described by the speaker?
   - 回答原文：Unavailable. One passage lists a section on challenges facing the Chinese economy, but does not connect it to the speaker or describe those challenges.
   - 取回來源：<https://sgp.fas.org/crs/row/RL33534.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.2647；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. Which population does the speaker refer to, and what is its latest reliable estimate?
   - 回答原文：Unavailable. The passages do not identify the population or provide an estimate.
   - 取回來源：<https://www.unodc.org/documents/data-and-analysis/Crime-statistics/International_Statistics_on_Crime_and_Justice.pdf>
2. Do independent census data or demographic estimates support a population exceeding 200 million at the time of the statement?
   - 回答原文：Unavailable. The Census Bureau passage describes its demographic database but gives no population figure or date for the statement.
   - 取回來源：<https://www.census.gov/programs-surveys/international-programs/about/idb.html>
3. What challenges does the surrounding statement identify, and what public indicators show their scale and possible causes?
   - 回答原文：Unavailable. The passages do not identify the challenges or provide relevant indicators or causes.
   - 取回來源：<https://unsdg.un.org/sites/default/files/UNDG-UNDAF-Companion-Pieces-7-Theory-of-Change.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.3191；官方 @0.25 通過 0。

### 獨立生成三次

1. If the population exceeds 200 million, how does growth cause current challenges, and could policy instead explain them? Check World Bank population and service-access trends over the past decade.
   - 回答原文：Unavailable. The passage does not connect population growth to the stated challenges or compare it with policy effects.
   - 取回來源：<https://www.unodc.org/documents/data-and-analysis/Crime-statistics/International_Statistics_on_Crime_and_Justice.pdf>
2. If the population exceeded 200 million, did its size intensify challenges, or did policy failures drive them, as World Bank per-capita indicators over the preceding decade might distinguish?
   - 回答原文：Unavailable. The passage concerns prison occupancy and does not address the population claim or its causes.
   - 取回來源：<https://www.unodc.org/documents/data-and-analysis/Crime-statistics/International_Statistics_on_Crime_and_Justice.pdf>
3. If the population exceeds 200 million, how does its size contribute to current challenges, and could governance or resource distribution better explain them?
   - 回答原文：Unavailable. The passage projects global humanitarian needs but does not establish how the population’s size, governance, or resource distribution explains the stated challenges.
   - 取回來源：<https://reliefweb.int/report/world/global-humanitarian-overview-2020-enarfrzh>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.3035；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If population exceeds 200 million, does population growth strain public services, or does underinvestment explain shortages better, according to World Bank per-capita health spending trends over the past decade?
   - 回答原文：Unavailable: The passage provides no health spending trends or evidence about service shortages.
   - 取回來源：<https://dhsprogram.com/pubs/pdf/fr222/fr222.pdf>
2. If population exceeds 200 million, does a growing working-age population ease economic pressures, or does insufficient job creation worsen them, according to World Bank employment rates over the past decade?
   - 回答原文：Unavailable: The passage provides no relevant employment rates or evidence about job creation.
   - 取回來源：<https://documents1.worldbank.org/curated/en/260581617988607640/pdf/Demographic-Trends-and-Urbanization.pdf>
3. If population exceeds 200 million, does uneven urban concentration drive infrastructure challenges, or do nationwide funding gaps explain them better, according to World Bank urbanization and infrastructure data over the past decade?
   - 回答原文：Unavailable: The passage does not provide the requested World Bank data or establish the causes of infrastructure challenges.
   - 取回來源：<https://www.nyc.gov/html/onenyc/downloads/pdf/publications/OneNYC.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.2794；官方 @0.25 通過 0。

## av-227

> Hindus are a minority in Kerala.

資料集判定：Refuted

### 直接提問

1. What percentage of Kerala’s population identifies as Hindu according to the latest available Indian census?
   - 回答原文：54.73% in the 2011 Census; the passages do not establish whether it is the latest available census.
   - 取回來源：<https://factcheck.afp.com/false-claim-circulates-online-video-shows-assault-hindu-woman-indian-state-kerala>
2. Do census data show that Hindus constitute a majority or minority of Kerala’s population?
   - 回答原文：Majority, according to the 2011 Census.
   - 取回來源：<https://mea.gov.in/Images/attach/amb/Volume_08.pdf>
3. How have Hindu population shares in Kerala changed across recent Indian censuses?
   - 回答原文：Unavailable.
   - 取回來源：<https://unstats.un.org/unsd/demographic-social/Standards-and-Methods/files/Principles_and_Recommendations/Population-and-Housing-Censuses/Series_M67rev3-E.pdf>

Terra 判定：Refuted。判定正確 1；來源命中 0；證據 METEOR 0.1465；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. What proportion of Kerala’s population identified as Hindu in the latest available census?
   - 回答原文：54.73% identified as Hindu in the latest census cited.
   - 取回來源：<https://www.census2011.co.in/data/religion/state/32-kerala.html>
2. Do more recent reliable estimates suggest that Hindus have become less than half of Kerala’s population?
   - 回答原文：Unavailable; the supplied passage gives no relevant recent estimate.
   - 取回來源：<https://dhsprogram.com/pubs/pdf/frind3/frind3-vol1andvol2.pdf>
3. Does the claim refer to Kerala as a whole or to a particular district, community, or voting population?
   - 回答原文：The claim refers to Kerala as a whole.
   - 取回來源：<https://www.supremecourt.gov/opinions/18pdf/18-966_bq7c.pdf>

Terra 判定：Refuted。判定正確 1；來源命中 1；證據 METEOR 0.1193；官方 @0.25 通過 0。

### 獨立生成三次

1. If Hindus are a minority in Kerala, what demographic changes caused it, or does census data show a majority? Check religious population shares in India’s 2011 census.
   - 回答原文：The passage says Hindus were a majority in every district except Malappuram, but gives no statewide 2011 population share.
   - 取回來源：<https://cloudflare-ipfs.com/ipfs/QmXoypizjW3WknFiJnKLwHCnL72vedxjQkDDP1mXWo6uco/wiki/Religions_of_Kerala.html>
2. If Hindus were a minority in Kerala, did migration drive that share, or did differing birth rates, as India's census population shares across 2001–2011 might distinguish?
   - 回答原文：Unavailable; the passage provides no migration, birth-rate, or population-share data.
   - 取回來源：<https://dhsprogram.com/pubs/pdf/frind3/frind3-vol1andvol2.pdf>
3. If Hindus are a minority in Kerala, what demographic changes explain their share, and could the claim instead reflect an incorrect population estimate?
   - 回答原文：Unavailable; the passage does not establish Kerala’s current religious shares or explain any demographic changes.
   - 取回來源：<https://mea.gov.in/Images/attach/amb/Volume_08.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1215；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If Hindus are a minority in Kerala, did differential population growth cause that status, or does migration better explain it, according to India's 2001–2011 census religion counts?
   - 回答原文：Unavailable; the passage says Hindus were a majority in 2011, but does not compare growth and migration.
   - 取回來源：<https://factcheck.afp.com/false-claim-circulates-online-video-shows-assault-hindu-woman-indian-state-kerala>
2. If Hindus are a minority in Kerala, does the state-level count reflect locally concentrated religious communities, or a broadly similar distribution across districts, according to India's 2011 census?
   - 回答原文：Unavailable; the passage gives no district-level distribution.
   - 取回來源：<https://factcheck.afp.com/false-claim-circulates-online-video-shows-assault-hindu-woman-indian-state-kerala>
3. If Hindus are a minority in Kerala, did historical conversion patterns contribute more than migration, or is the evidence inconclusive, according to Kerala census religion counts from 1901–2011?
   - 回答原文：Unavailable; the passage does not compare historical conversion and migration.
   - 取回來源：<https://factcheck.afp.com/false-claim-circulates-online-video-shows-assault-hindu-woman-indian-state-kerala>

Terra 判定：Refuted。判定正確 1；來源命中 0；證據 METEOR 0.1565；官方 @0.25 通過 0。

## av-245

> Potential voter fraud in the 2020 U.S Presidential Election is caused by mail-in ballots being sent to a mans  deceased parents in Mercer County in New Jersey.

資料集判定：Refuted

### 直接提問

1. Were mail-in ballots sent to a man's deceased parents in Mercer County, New Jersey, during the 2020 election?
   - 回答原文：Unavailable. The passage does not say whether ballots were sent to the man's deceased parents.
   - 取回來源：<https://www.nj.gov/state/elections/assets/pdf/publications/njvotes-faq-2020-0923.pdf>
2. Were any ballots issued in the deceased parents’ names completed, returned, or counted in the 2020 election?
   - 回答原文：Unavailable. The passage does not say whether any such ballots were completed, returned, or counted.
   - 取回來源：<https://www.eac.gov/sites/default/files/eac_assets/1/6/2016_EAVS_Comprehensive_Report.pdf>
3. What safeguards did Mercer County use in 2020 to identify deceased voters and prevent fraudulent mail-in votes?
   - 回答原文：Unavailable. The passages do not describe Mercer County’s safeguards.
   - 取回來源：<https://www.wvlegislature.gov/legisdocs/publications/bluebook/WVS_Bluebook_1934.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.0279；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. Did Mercer County officials send 2020 presidential election mail-in ballots to the man's deceased parents, and what records support the account?
   - 回答原文：Unavailable. The supplied passage does not address the alleged ballots or supporting records.
   - 取回來源：<https://www.wvlegislature.gov/legisdocs/publications/bluebook/WVS_Bluebook_1934.pdf>
2. Were any ballots issued in their names returned or counted, according to publicly available election records or official investigations?
   - 回答原文：Unavailable. The supplied passage does not say whether ballots were returned or counted.
   - 取回來源：<https://trumpwhitehouse.archives.gov/sites/whitehouse.gov/files/docs/comments-received-june-29-through-july-11-2017.pdf>
3. Could outdated voter rolls or mail delivery errors explain the reported ballots, and what evidence distinguishes those possibilities from attempted fraud?
   - 回答原文：Unavailable. One passage asserts that outdated voter rolls could affect all-mail voting, but provides no evidence about this case or attempted fraud.
   - 取回來源：<https://oversight.house.gov/wp-content/uploads/2020/09/2020-09-23-How-Democrats-Are-Attempting-to-Sow-Uncertainty-Inaccuracy-and-Delay-in-the-2020-Election.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.0261；官方 @0.25 通過 0。

### 獨立生成三次

1. If ballots reached deceased voters, did mailing practices enable fraudulent votes, or were safeguards effective? Check Mercer County election records for ballots issued and counted in 2020.
   - 回答原文：Unavailable. The passage lists ballot reporting categories but provides no Mercer County 2020 records or evidence of fraud or safeguards.
   - 取回來源：<https://www.eac.gov/sites/default/files/eac_assets/1/6/2016_EAVS_Comprehensive_Report.pdf>
2. If ballots reached deceased parents in Mercer County in 2020, did outdated records enable fraudulent votes, or were safeguards effective, as county election records of returned ballots might distinguish?
   - 回答原文：Unavailable. The passage lists “voter deceased” as a category but provides no returned-ballot records or evidence about safeguards.
   - 取回來源：<https://www.eac.gov/sites/default/files/eac_assets/1/6/2016_EAVS_Comprehensive_Report.pdf>
3. If ballots were mailed to deceased parents in Mercer County, how could they lead to fraudulent votes, and could safeguards have prevented their use?
   - 回答原文：Unavailable. The passage provides no information about the alleged ballots, fraudulent use, or safeguards.
   - 取回來源：<https://www.wvlegislature.gov/legisdocs/publications/bluebook/WVS_Bluebook_1934.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.0293；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If ballots reached deceased parents in Mercer County, did outdated voter rolls enable fraudulent votes, or were no votes recorded for them, according to New Jersey election investigations covering 2020?
   - 回答原文：Unavailable. The supplied passage does not say whether votes were recorded for the deceased parents.
   - 取回來源：<https://www.fec.gov/resources/cms-content/documents/federalelections2016.pdf>
2. If ballots reached deceased parents in Mercer County, did ballot delivery result from delayed death-record updates, or were election notices mistaken for ballots, according to 2020 county election records?
   - 回答原文：Unavailable. The supplied passage does not explain what was delivered or why.
   - 取回來源：<https://www.nj.gov/state/elections/election-information-2020.shtml>
3. If deceased voters' ballots were mailed in Mercer County, did signature verification prevent their misuse, or did verification failures permit fraudulent votes, according to New Jersey's 2020 election investigations?
   - 回答原文：Unavailable. The supplied passage does not describe the outcome of any relevant investigation or whether signature verification prevented misuse.
   - 取回來源：<https://portal.ct.gov/-/media/Office-of-the-Governor/Executive-Orders/Others/Governor-Dannel-P-Malloy--Executive-Order-No-64.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.0294；官方 @0.25 通過 0。

## av-272

> The State of Massachusetts committed voter fraud by deleting over one million ballot images during the 2020 Presidential Election.

資料集判定：Refuted

### 直接提問

1. Did Massachusetts delete more than one million ballot images from the 2020 presidential election?
   - 回答原文：Unavailable. The supplied passages do not establish whether Massachusetts deleted ballot images.
   - 取回來源：<https://elections.maryland.gov/elections/2020/index.html>
2. What ballot-image retention requirements applied in Massachusetts after the 2020 election, and were they violated?
   - 回答原文：Unavailable. The passages do not state Massachusetts retention requirements or whether they were violated.
   - 取回來源：<https://ballotpedia.org/Shiva_Ayyadurai>
3. Is there evidence that any deletion of Massachusetts ballot images changed votes or constituted election fraud?
   - 回答原文：Unavailable. The passages provide no evidence that deletion changed votes or constituted fraud.
   - 取回來源：<https://actionnetwork.org/petitions/save-the-ballot-images-for-over-11-million-registered-voters-in-florida?fbclid=IwAR3va_v3ML3yoMPtPibp2E_WULCBlAlbjdehoOeUVclLWHIl7InmRHfZcoo>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1738；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. What evidence shows that Massachusetts election officials deleted more than one million ballot images from the 2020 presidential election?
   - 回答原文：Unavailable. The supplied passage provides no evidence that Massachusetts officials deleted ballot images.
   - 取回來源：<https://actionnetwork.org/petitions/save-the-ballot-images-for-over-11-million-registered-voters-in-florida?fbclid=IwAR3va_v3ML3yoMPtPibp2E_WULCBlAlbjdehoOeUVclLWHIl7InmRHfZcoo>
2. Which Massachusetts jurisdictions created ballot images, and what retention rules applied to those images in 2020?
   - 回答原文：Unavailable. The supplied passage identifies neither Massachusetts jurisdictions nor applicable retention rules.
   - 取回來源：<https://cseweb.ucsd.edu/~kmowery/papers/ballot-image-verification.pdf>
3. Do public audits or investigations indicate intentional fraud, routine system behavior, or another explanation for any missing images?
   - 回答原文：Unavailable. The supplied passage does not discuss investigations into missing ballot images or establish fraud.
   - 取回來源：<https://www.fec.gov/resources/cms-content/documents/feca.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1585；官方 @0.25 通過 0。

### 獨立生成三次

1. If Massachusetts deleted ballot images, did deletion conceal fraud, or reflect retention practices? Check 2020 election records and audits for missing images and discrepancies with paper ballots.
   - 回答原文：Unavailable. The passages provide no Massachusetts 2020 election records, audits, or comparisons of images with paper ballots.
   - 取回來源：<https://actionnetwork.org/petitions/save-the-ballot-images-for-over-11-million-registered-voters-in-florida?fbclid=IwAR3va_v3ML3yoMPtPibp2E_WULCBlAlbjdehoOeUVclLWHIl7InmRHfZcoo>
2. If Massachusetts deleted ballot images after the 2020 election, did that conceal fraudulent counting, or reflect routine retention practices, as state retention records and audit discrepancies from 2020–2022 might distinguish?
   - 回答原文：Unavailable. The passages contain no Massachusetts retention records or audit discrepancies for 2020–2022.
   - 取回來源：<https://www.utpb.edu/university-offices/operating-procedures/docs/part_vi.pdf>
3. If Massachusetts deleted over one million ballot images after the 2020 election, did that enable voter fraud, or did routine retention practices explain their absence?
   - 回答原文：Unavailable. The passages do not establish that Massachusetts deleted ballot images, why any images were absent, or whether fraud occurred.
   - 取回來源：<https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/downloads/som107ap_pp_guidelines_ltcf.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.2205；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If Massachusetts deleted over one million 2020 ballot images, did deletion conceal fraudulent votes, or were paper ballots retained for verification, according to state election records from 2020–2022?
   - 回答原文：Unavailable. The supplied passage discusses ballot images in Florida and says nothing about Massachusetts paper ballots or fraudulent votes.
   - 取回來源：<https://actionnetwork.org/petitions/save-the-ballot-images-for-over-11-million-registered-voters-in-florida?fbclid=IwAR3va_v3ML3yoMPtPibp2E_WULCBlAlbjdehoOeUVclLWHIl7InmRHfZcoo>
2. If Massachusetts deleted over one million ballot images, did a statewide directive cause deletion, or did local equipment practices explain it, according to 2020–2022 municipal election records?
   - 回答原文：Unavailable. The supplied passage concerns Maryland’s 2022 election and does not address Massachusetts deletion practices.
   - 取回來源：<https://elections.maryland.gov/voting_system/ballot_audit_plan_automated.html>
3. If Massachusetts deleted over one million 2020 ballot images, did deletion impair audits, or did retained records support verification, according to Massachusetts election audit reports from 2020–2022?
   - 回答原文：Unavailable. The supplied passage lists Massachusetts Senate elections but provides no audit findings or information about retained records.
   - 取回來源：<https://ballotpedia.org/Shiva_Ayyadurai>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.2036；官方 @0.25 通過 0。

## av-295

> Trump campaign asked Joe Biden to release a list of potential Supreme Court picks only after Ginsburg’s passing

資料集判定：Refuted

### 直接提問

1. Did the Trump campaign ask Joe Biden to release potential Supreme Court nominees before Ruth Bader Ginsburg died?
   - 回答原文：Yes. The Trump campaign requested a list before Ginsburg died, including on September 9 and September 17.
   - 取回來源：<https://www.presidency.ucsb.edu/documents/trump-campaign-press-release-correct-the-record-fact-checking-bidens-philadelphia-speech>
2. When did the Trump campaign first publicly request that Biden release a list of potential Supreme Court nominees?
   - 回答原文：Unavailable. The passages identify requests on September 9 and September 17 but do not establish the first public request.
   - 取回來源：<https://www.presidency.ucsb.edu/documents/trump-campaign-press-release-correct-the-record-fact-checking-bidens-philadelphia-speech>
3. How did the Trump campaign’s requests for Biden’s Supreme Court list change before and after Ginsburg’s death?
   - 回答原文：The campaign repeatedly demanded a list before her death; afterward, it criticized Biden for saying he would not release one.
   - 取回來源：<https://www.cnn.com/2020/09/20/politics/fact-check-biden-supreme-court-list-ginsburg/index.html>

Terra 判定：Refuted。判定正確 1；來源命中 0；證據 METEOR 0.1725；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. When did the Trump campaign first publicly ask Joe Biden to release a list of potential Supreme Court nominees?
   - 回答原文：Unavailable. The passage mentions Biden’s June pledge but does not establish when the Trump campaign first publicly made the request.
   - 取回來源：<https://www.presidency.ucsb.edu/documents/trump-campaign-press-release-correct-the-record-fact-checking-bidens-philadelphia-speech>
2. Did Trump campaign statements, advertisements, or public remarks make that request before Ruth Bader Ginsburg died on September 18, 2020?
   - 回答原文：Unavailable. The passages establish that Ginsburg died on September 18, 2020, but do not establish whether the campaign made the request before then.
   - 取回來源：<https://www.theguardian.com/us-news/2020/sep/19/ruth-bader-ginsburg-obituary>
3. Were earlier requests attributed to the Trump campaign, to Trump personally, or to other Republicans, and how does that distinction affect the claim?
   - 回答原文：Unavailable. The supplied passages do not identify earlier requests or attribute them to the campaign, Trump personally, or other Republicans. That distinction matters because the claim concerns the campaign specifically.
   - 取回來源：<https://www.justice.gov/storage/120919-examination.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1701；官方 @0.25 通過 0。

### 獨立生成三次

1. If Trump’s campaign requested Biden’s court picks after Ginsburg’s death, did the vacancy prompt it, or had the campaign asked earlier? Check campaign statements before and after September 18, 2020.
   - 回答原文：The campaign had already asked Biden to release a list, including in statements on September 9 and September 17, before Ginsburg’s death.
   - 取回來源：<https://www.cnn.com/2020/09/20/politics/fact-check-biden-supreme-court-list-ginsburg/index.html>
2. If the Trump campaign requested Biden's Supreme Court list after Ginsburg's death, did the vacancy prompt it, or was the request already planned, as campaign statements before and after might distinguish?
   - 回答原文：The request had been made earlier, on September 9 and September 17. The passage does not establish whether any later request was planned.
   - 取回來源：<https://www.cnn.com/2020/09/20/politics/fact-check-biden-supreme-court-list-ginsburg/index.html>
3. If the Trump campaign requested Biden’s Supreme Court list after Ginsburg’s death, did her passing prompt the request, or had the campaign made similar requests earlier?
   - 回答原文：The campaign had made similar requests before her death, including on September 9 and September 17.
   - 取回來源：<https://www.cnn.com/2020/09/20/politics/fact-check-biden-supreme-court-list-ginsburg/index.html>

Terra 判定：Refuted。判定正確 1；來源命中 0；證據 METEOR 0.1841；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If Trump's campaign requested Biden's Supreme Court list only after Ginsburg's death, did the vacancy prompt the request, or did earlier campaign statements make it part of an existing strategy?
   - 回答原文：Earlier campaign statements made the request part of an existing strategy: the campaign demanded a list on September 9 and September 17, before Ginsburg’s death.
   - 取回來源：<https://www.cnn.com/2020/09/20/politics/fact-check-biden-supreme-court-list-ginsburg/index.html>
2. If Trump's campaign first made that request after Ginsburg's death, was it intended to mobilize conservative voters, or to scrutinize Biden's judicial priorities, according to campaign statements from September 2020?
   - 回答原文：Unavailable. The passage does not establish the campaign’s motive; it does show that the request preceded Ginsburg’s death.
   - 取回來源：<https://www.cnn.com/2020/09/20/politics/fact-check-biden-supreme-court-list-ginsburg/index.html>
3. If the campaign requested Biden's list only after Ginsburg's death, did the request reflect a new contrast with Trump, or a continuation of earlier messaging, according to 2020 campaign archives?
   - 回答原文：It continued earlier messaging. The campaign had already called on Biden to release a list before Ginsburg’s death.
   - 取回來源：<https://www.cnn.com/2020/09/20/politics/fact-check-biden-supreme-court-list-ginsburg/index.html>

Terra 判定：Refuted。判定正確 1；來源命中 0；證據 METEOR 0.1742；官方 @0.25 通過 0。

## av-435

> Igbo people In Nigeria (Igbo people are found in southeastern Nigeria) are the richest people per capita in Africa.

資料集判定：Not Enough Evidence

### 直接提問

1. What reliable data compare per capita wealth among African ethnic groups, and do they rank Igbo people first?
   - 回答原文：Unavailable. The passages provide no comparison of per capita wealth among African ethnic groups or ranking of Igbo people.
   - 取回來源：<https://www.statistics.sl/images/StatisticsSL/Documents/Census/2015/2015_census_national_analytical_report.pdf>
2. How do measures of income, assets, and household wealth affect comparisons between Igbo people and other African populations?
   - 回答原文：Unavailable. The passages mention household wealth but provide no comparative income, asset, or wealth data.
   - 取回來源：<https://dhsprogram.com/pubs/pdf/FR359/FR359.pdf>
3. What evidence establishes the geographic distribution and population size of Igbo people in Nigeria and elsewhere?
   - 回答原文：Unavailable. The passages provide no evidence of the geographic distribution or population size of Igbo people.
   - 取回來源：<https://www.statistics.sl/images/StatisticsSL/Documents/Census/2015/2015_census_national_analytical_report.pdf>

Terra 判定：Not Enough Evidence。判定正確 1；來源命中 0；證據 METEOR 0.1707；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. What reliable, comparable data on income or wealth per person exist for Igbo people and other African populations?
   - 回答原文：Unavailable. The passages provide no comparable income or wealth data for Igbo people and other African populations.
   - 取回來源：<https://www.ahrq.gov/sites/default/files/publications/files/iomracereport.pdf>
2. How do estimates change when comparing household wealth, individual income, purchasing power, and the geographic distribution of Igbo people?
   - 回答原文：Unavailable. The passages explain that household wealth and income differ, but provide no estimates for Igbo people or comparisons using purchasing power or geography.
   - 取回來源：<https://www.brookings.edu/articles/examining-the-black-white-wealth-gap/>
3. Could regional economic differences, migration, or unequal wealth distribution explain apparent Igbo prosperity without establishing the highest per-capita wealth in Africa?
   - 回答原文：Unequal wealth distribution could make prosperity appear concentrated, but the passages provide no Igbo-specific evidence on inequality, regional differences, or migration.
   - 取回來源：<https://www.un.org/africarenewal/magazine/december-2017-march-2018/closing-africa%E2%80%99s-wealth-gap>

Terra 判定：Not Enough Evidence。判定正確 1；來源命中 0；證據 METEOR 0.1720；官方 @0.25 通過 0。

### 獨立生成三次

1. If Igbo Nigerians rank first in African wealth per capita, does entrepreneurship explain it, or regional selection? Would prospective World Bank household wealth surveys across Africa challenge either explanation?
   - 回答原文：Unavailable. The passage gives within-country relative wealth ranks, but no Igbo ranking or evidence comparing entrepreneurship with regional selection. It does not describe prospective World Bank surveys.
   - 取回來源：<https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1002968>
2. Using Afrobarometer’s 2019–2021 household-asset data, if Igbo respondents rank highly, does entrepreneurship explain their wealth, or do sampling and asset measures weaken the Africa-wide claim?
   - 回答原文：Unavailable. The passage does not provide Afrobarometer data or Igbo rankings. Its asset-based ranks are relative within each country, so they do not establish an Africa-wide ranking.
   - 取回來源：<https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1002968>
3. If Igbo people have Africa’s highest per-capita wealth, does enterprise explain it better than regional sampling or measurement differences, as prospective Nigerian and African household wealth surveys could test?
   - 回答原文：Unavailable. The passage says an NDHS wealth proxy may differ from direct wealth measurement, but it provides no Igbo ranking or evidence comparing enterprise with regional sampling.
   - 取回來源：<https://eprints.soton.ac.uk/434583/1/Optimising_Immunisation_OAO_070719b.pdf>

Terra 判定：Not Enough Evidence。判定正確 1；來源命中 0；證據 METEOR 0.1558；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If Igbo people rank highest, do business networks explain it, or does household wealth data show other African groups rank higher? What would comparable surveys for 2020–2025 show?
   - 回答原文：Unavailable. The passage describes wealth rankings within countries, but provides no comparable rankings of African groups or evidence about business networks for 2020–2025.
   - 取回來源：<https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1002968>
2. If Igbo wealth leads, does migration-driven income explain it, or do regional living costs erase the advantage? What would World Bank household survey purchasing-power-adjusted figures for 2020–2025 show?
   - 回答原文：Unavailable. The passage contains survey questions but no purchasing-power-adjusted figures, migration income, or living-cost comparisons.
   - 取回來源：<https://dhsprogram.com/pubs/pdf/fr293/fr293.pdf>
3. Could an apparent Igbo lead reflect selective sampling rather than broad prosperity? Would Nigeria’s National Bureau of Statistics household wealth distributions for 2020–2025 reveal widespread gains or concentrated wealth?
   - 回答原文：Unavailable. The passage lists report topics but provides no wealth distributions or evidence about sampling, widespread gains, or concentration.
   - 取回來源：<https://dhsprogram.com/pubs/pdf/FR359/FR359.pdf>

Terra 判定：Not Enough Evidence。判定正確 1；來源命中 0；證據 METEOR 0.1695；官方 @0.25 通過 0。

## av-494

> The Obama-Biden administration secretly launched a surveillance operation on the Trump campaign.

資料集判定：Refuted

### 直接提問

1. Did the Obama administration authorize surveillance specifically targeting Donald Trump's 2016 presidential campaign, and what evidence supports the conclusion?
   - 回答原文：Unavailable. The supplied passages do not establish whether the administration authorized surveillance targeting the campaign.
   - 取回來源：<http://www.intelligence.senate.gov/sites/default/files/94755_II.pdf>
2. What did investigations conclude about the FBI's 2016 inquiry into Trump campaign associates and its legal basis?
   - 回答原文：The FBI opened Crossfire Hurricane to investigate possible collusion between the Trump campaign and Russia. Mueller later found insufficient evidence to conclude that the campaign conspired with the Kremlin. The passage does not state the inquiry’s legal basis.
   - 取回來源：<https://www.bbc.com/news/world-us-canada-50720345>
3. Were any Trump campaign associates subject to surveillance warrants, and what did official reviews find about how those warrants were obtained?
   - 回答原文：Unavailable. The supplied passages do not establish whether campaign associates were subject to surveillance warrants or what official reviews found about them.
   - 取回來源：<https://www.ic3.gov/Media/PDF/AnnualReport/2012_IC3Report.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 0；證據 METEOR 0.1426；官方 @0.25 通過 0。

### 直接提問＋評分準則

1. What publicly available records establish whether the Obama administration authorized surveillance targeting the Trump campaign itself?
   - 回答原文：The supplied passages do not establish whether the Obama administration authorized surveillance targeting the Trump campaign itself.
   - 取回來源：<https://www.npr.org/2020/08/14/902518714/ex-fbi-lawyer-charged-in-case-linked-to-alleged-abuse-of-surveillance-power>
2. What did investigations find about surveillance of individual campaign associates, its legal basis, and any connections to the campaign?
   - 回答原文：One passage says authorities surveilled Carter Page during the Obama and Trump administrations and that he was never charged. It does not establish the surveillance’s legal basis or his connection to the campaign. Another says analysts focused on Russian interference and possible connections to the campaign.
   - 取回來源：<https://www.justice.gov/storage/120919-examination.pdf>
3. Do public records support a covert political operation, or do they better fit a counterintelligence investigation into specific individuals and Russian interference?
   - 回答原文：The passages do not establish a covert political operation or provide enough detail to determine the full nature of the investigation.
   - 取回來源：<https://georgewbush-whitehouse.archives.gov/wmd/text/report.html>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 1；證據 METEOR 0.1587；官方 @0.25 通過 0。

### 獨立生成三次

1. If the Obama-Biden administration secretly surveilled the Trump campaign, was it politically directed or an intelligence investigation? Would 2016 FBI records support either explanation?
   - 回答原文：Unavailable. The passage alleges illegal surveillance but provides no 2016 FBI records or evidence establishing its purpose.
   - 取回來源：<https://judiciary.house.gov/sites/evo-subsites/republicans-judiciary.house.gov/files/2020-07/2020-07-28-Examining-Democrat-Allegations-Against-Attorney-General-William-P-Barr.pdf>
2. If Trump campaign surveillance occurred in 2016, do the Justice Department inspector general’s 2019 findings on FISA authorizations support a Russia-investigation rationale or politically directed targeting?
   - 回答原文：Unavailable. The passage identifies the inspector general’s office but provides no findings on FISA authorizations.
   - 取回來源：<https://www.oversight.gov/sites/default/files/oig-reports/e1802.pdf>
3. If Obama administration surveillance involved Trump’s campaign, was it politically directed, or explained by an authorized counterintelligence investigation, as the public Mueller report could help test?
   - 回答原文：The excerpt describes a counterintelligence investigation and says the intention was not to collect political intelligence. It does not establish whether the administration launched surveillance of the campaign or whether any surveillance was politically directed.
   - 取回來源：<https://www.justice.gov/storage/120919-examination.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 1；證據 METEOR 0.1902；官方 @0.25 通過 0。

### Hypogen 聯合設計

1. If surveillance occurred, did national-security concerns drive it, or was it politically directed? Would the 2019 Justice Department inspector general report show documented investigative grounds or evidence of political direction?
   - 回答原文：Unavailable. The supplied passage does not describe the investigation’s grounds or whether it was politically directed.
   - 取回來源：<https://www.oversight.gov/sites/default/files/oig-reports/e1802.pdf>
2. Did the FBI’s 2016 investigation target the campaign as an organization, or specific associates? Would the 2019 Justice Department inspector general report identify campaign-wide collection or surveillance of individuals?
   - 回答原文：Unavailable. The supplied passage does not identify the investigation’s targets or surveillance.
   - 取回來源：<https://www.oversight.gov/sites/default/files/oig-reports/e1802.pdf>
3. If senior administration officials knew of surveillance, did they direct it, or receive routine briefings? Would the 2020 Senate Intelligence Committee report document orders or only briefings during 2016–2017?
   - 回答原文：Unavailable. The passage mentions intelligence briefings provided to both campaigns in August and September 2016, but does not say whether senior officials directed surveillance or received briefings about it.
   - 取回來源：<https://www.justice.gov/storage/120919-examination.pdf>

Terra 判定：Not Enough Evidence。判定正確 0；來源命中 1；證據 METEOR 0.1599；官方 @0.25 通過 0。

