"""Run after the seal and scoring. Render all three raw replies and shared inputs."""
from .trial import read

NAMES = {"1397187":"lululemon","723125":"Micron","796343":"Adobe","898293":"Jabil"}


def render():
    prompts, replies = read("prompts.json"), read("seal.json")
    cases = read("results.json")["cases"]
    print("# V15 全部 20 題與 60 份首答\n")
    print("公司與日期在評分時附加。每組下方只省略末端等長填充。\n")
    for i,r in enumerate(cases,1):
        print(f"## {i} · {NAMES[r['cik']]} · {r['date']}\n")
        for arm,title in [("native","原生 Astra"),("proposal","V15 機制提示"),("masked","遮蔽營運證據")]:
            k = r["keys"][arm]
            print(f"### {title}\n")
            print("\n".join(prompts[k].splitlines()[:2])+"\n")
            print("```json\n"+replies[k]["reply"]+"\n```\n")
        s = r["scores"]
        print(f"實際營收指數 {r['y']:.4f}，AI 權重 {r['weight']:.0%}，選擇理由 {r['reason']}。\n")
        print("| 原生 | 經驗分布 | V14 | 轉折統計 | V15 |\n|---:|---:|---:|---:|---:|")
        print("| "+" | ".join(f"{s[k]:.4f}" for k in ["native","empirical","v14","statistical","v15"])+" |\n")


if __name__ == "__main__":
    render()
