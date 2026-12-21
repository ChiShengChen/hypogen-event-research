from pathlib import Path
import json
from research.news_v19.sources import extract
T='ADI DG LOW WSM HD LEVI SMPL BF-B STZ PM MO UNFI CHEF BBWI BKE DKS ASO AEO THO WGO VRA OXM COTY EL'.split()
S='半導體 零售 家居零售 家具零售 建材零售 牛仔服飾 零食 酒類 葡萄酒 煙草 煙草 食品批發 餐飲批發 個人護理 服飾零售 體育零售 體育零售 服飾零售 休旅車 休旅車 服飾 行銷服飾 美妝 化妝品'.split()
d={}
for t,s in zip(T,S,strict=True):
 p=Path('/tmp/h18')/(t+'.gz') if t in T[:6] else Path('/tmp/h20')/(t+'.gz')
 d[t]=extract(p,s)
Path('/tmp/h13/research/news_v20/releases.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
