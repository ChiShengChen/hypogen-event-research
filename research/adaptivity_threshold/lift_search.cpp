#include <algorithm>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <unordered_map>

using namespace std;
constexpr int INF = 4096;
struct Range {
  int l, h;
};
struct A {
  Range ray[2];
}; // positive, negative
struct S {
  A x[3];
};
int K;

struct Hull {
  int lo[6] = {INF, INF, INF, INF, INF, INF};
  int hi[6] = {-INF, -INF, -INF, -INF, -INF, -INF};
  void add(int i, int sign, int l, int h) {
    lo[i] = min(lo[i], l);
    hi[i] = max(hi[i], h);
    lo[3 + i] = min(lo[3 + i], sign ? -h : l);
    hi[3 + i] = max(hi[3 + i], sign ? -l : h);
  }
};
// On the unit grid, every nonzero loser opposes the winner. The
// projections below intersect a winning ray with the residual band.
bool rays(S &x, int i, int s, Hull *r) {
  int j = (i + 1) % 3, k = (i + 2) % 3;
  auto w = x.x[i].ray[s], a = x.x[j].ray[1 - s], b = x.x[k].ray[1 - s];
  if (a.l > a.h || b.l > b.h)
    return false;
  int l = max({w.l, a.l + 1, b.l + 1, a.l + b.l - 1}),
      h = min(w.h, a.h + b.h + 1);
  if (l > h)
    return false;
  if (r) {
    r->add(i, s, l, h);
    r->add(j, 1 - s, max(a.l, l - b.h - 1), min({a.h, h - 1, h - b.l + 1}));
    r->add(k, 1 - s, max(b.l, l - a.h - 1), min({b.h, h - 1, h - a.l + 1}));
  }
  return true;
}
int small(S &x, int d) {
  Hull g[2];
  int z = 0;
  for (int i = 0; i < 3; i++) {
    Hull *r = (d == 1 && z < 2) ? &g[z] : nullptr;
    if (r ? (rays(x, i, 0, r) | rays(x, i, 1, r))
          : (rays(x, i, 0, r) || rays(x, i, 1, r)))
      ++z;
    if (z == 3)
      return 0;
  }
  if (z <= 1)
    return 1;
  if (d == 1)
    for (int j = 0; j < 6; j++)
      if (g[0].hi[j] < g[1].lo[j] || g[1].hi[j] < g[0].lo[j])
        return 1;
  return 0;
}
S shrink(S x, int j, int v, bool high) {
  for (int s = 0; s < 2; s++) {
    auto &r = x.x[j % 3].ray[s];
    bool rev = s && j >= 3;
    if (rev != high)
      r.l = max(r.l, rev ? -v : v);
    else
      r.h = min(r.h, rev ? -v : v);
  }
  return x;
}
struct Key {
  uint32_t a[4];
  bool operator==(Key const &k) const { return memcmp(a, k.a, 16) == 0; }
};
struct Hash {
  size_t operator()(Key const &k) const {
    uint64_t v = k.a[0];
    for (int j = 1; j < 4; j++)
      v = v * 1000000007 + k.a[j];
    v ^= v >> 32;
    v *= 0x9e3779b97f4a7c15ULL;
    return v ^ (v >> 32);
  }
};
Key code(S &x, int d) {
  Key a, b;
  a.a[3] = b.a[3] = d;
  for (int i = 0; i < 3; i++) {
    unsigned r[2];
    for (int s = 0; s < 2; s++) {
      auto z = x.x[i].ray[s];
      r[s] = z.h < z.l ? 0 : 1 + z.l * 256 + z.h;
    }
    a.a[i] = (r[0] << 16) + r[1];
    b.a[i] = (r[1] << 16) + r[0];
  }
  sort(a.a, a.a + 3);
  sort(b.a, b.a + 3);
  return memcmp(a.a, b.a, 12) < 0 ? a : b;
}
unordered_map<Key, bool, Hash> db;
bool win(S x, int d, int *proof = nullptr) {

  if (d == 1)
    return small(x, d);
  auto key = code(x, d);
  if (!proof) {
    auto it = db.find(key);
    if (it != db.end())
      return it->second;
  }
  if (small(x, d))
    return true;
  for (int f = 0; f < 6; f++) {
    int l = INF, h = -INF;
    for (int s = 0; s < 2; s++) {
      auto z = x.x[f % 3].ray[s];
      if (z.h < z.l)
        continue;
      l = min(l, f >= 3 && s ? -z.h : z.l);
      h = max(h, f >= 3 && s ? -z.l : z.h);
    }
    // If the whole state is already hard at one less depth, an extreme
    // split can be omitted during search. Pivots use inclusive restrictions.
    while (l < h) {
      int v = l + (h - l + 1) / 2;
      if (!win(shrink(x, f, v, true), d - 1)) {
        l = v;
        continue;
      }
      if (!win(shrink(x, f, v - 1, false), d - 1)) {
        h = v - 1;
        continue;
      }
      if ((d > 2 || K < 50) && db.size() < 4500000)
        db[key] = true;
      return true;
    }
    if (proof)
      proof[f] = l;
  }
  if ((d > 2 || K < 50) && db.size() < 4500000)
    db[key] = false;
  return false;
}
// Six signed one-byte pivots per internal node in preorder. The
// independent Python checker reads the entire tree without pruning.
void emit(S x, int d) {
  if (d == 1)
    return;
  int pivots[6] = {};
  if (win(x, d, pivots))
    throw runtime_error("feasible");
  for (int v : pivots)
    cout.put(char(v));
  for (int f = 0; f < 6; f++) {
    emit(shrink(x, f, pivots[f], true), d - 1);
    emit(shrink(x, f, pivots[f], false), d - 1);
  }
}
int main(int argc, char **argv) {
  K = argc == 2 ? stoi(argv[1]) : 42;
  if (K != 42 && K != 83)
    return 2;
  S x;
  for (auto &a : x.x)
    for (auto &r : a.ray)
      r = {0, K};
  emit(x, K == 42 ? 7 : 8);
}
