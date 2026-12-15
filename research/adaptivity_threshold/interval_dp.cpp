#include <algorithm>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <unordered_map>

using namespace std;
struct Box {
  int l[3], u[3];
};
int s = 1;
// Is a rival able to beat p on this outer bin box?
bool risk(const Box &x, int p, int a, int b) {
  auto &l = x.l, &u = x.u;
  if (l[p] <= 1 && max({l[a], l[b], l[p] + 1}) <= min(u[a], u[b]))
    return true;
  int h0 = max({l[a], l[b] + 1, l[p] + 1, l[p] + l[b] - s});
  if (h0 > u[a])
    return false;
  int h = max(h0, min(u[a], min(u[b], u[p]) + 1));
  return h - min(u[p], h - 1) - min(u[b], h - 1) <= s + 1;
}
// Three sorted interval pairs, two bytes each, plus depth. Values 1..3
// are leaves. A split is 3*(threshold+1) plus the sorted axis.
unordered_map<uint64_t, int> db;

int solve(Box x, int d) {

  for (int i = 0; i < 3; i++) {
    int j = (i + 1) % 3, k = (i + 2) % 3;
    if (!risk(x, i, j, k) && !risk(x, i, k, j))
      return i + 1;
  }
  if (!d)
    return 0;
  int a[3] = {0, 1, 2};
  sort(a, a + 3, [&](int i, int j) {
    return pair(x.u[i], x.l[i]) > pair(x.u[j], x.l[j]);
  });
  uint64_t key = d;
  for (int i : a)
    key = (key << 16) | (x.u[i] << 8) | x.l[i];
  auto it = db.find(key);
  if (it != db.end()) {
    if (it->second == 0)
      return 0;
    return a[it->second % 3] + 3 * (it->second / 3);
  }
  int ans = 0;
  for (int ix = 0; ix < 3; ix++) {
    int i = a[ix];
    if (ix && x.u[i] == x.u[a[ix - 1]] && x.l[i] == x.l[a[ix - 1]])
      continue;
    int l = x.l[i], h = x.u[i] + 1;
    while (h - l > 1) {
      int m = (l + h) / 2;
      Box p = x, n = x;
      p.l[i] = m;
      n.u[i] = m - 1;
      if (!solve(n, d - 1)) {
        h = m;
        continue;
      }
      if (!solve(p, d - 1)) {
        l = m;
        continue;
      }
      ans = 3 * (m + 1) + ix;
      break;
    }
    if (ans)
      break;
  }
  if (db.size() < 9000000)
    db[key] = ans;
  return ans ? ans / 3 * 3 + a[ans % 3] : 0;
}
void emit(Box x, int d) {
  auto v = solve(x, d);
  if (v <= 3) {
    cout << v - 1;
    return;
  }
  int i = v % 3, t = v / 3 - 1;
  Box p = x, n = x;
  p.l[i] = t;
  n.u[i] = t - 1;
  cout << "[" << i << "," << t << ",";
  emit(p, d - 1);
  cout << ",";
  emit(n, d - 1);
  cout << "]";
}
int main(int argc, char **argv) {
  if (argc != 4)
    return 2;
  int K = stoi(argv[1]), d = stoi(argv[2]);
  s = stoi(argv[3]);
  if (K < 1 || K > 126 || d < 1 || d > 15 || s < 1 || s > 2)
    return 2;
  Box x = {{0, 0, 0}, {2 * K + 3, K, K}};
  if (!solve(x, d))
    return 1;
  emit(x, d);
}
