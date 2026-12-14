// Standalone preorder checker for a signed unit grid. No search or memoization.
// Compile with C++17 and feed the decompressed proof on stdin.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
using namespace std;
struct Box {
  array<int, 6> low, high;
  Box(int k) {
    low = {0, 0, 0, -k, -k, -k};
    high.fill(k);
  }
  pair<int, int> range(int i, int sign) const {
    int l = low[i], h = high[i];
    if (sign > 0)
      return {max(l, low[i + 3]), min(h, high[i + 3])};
    return {max(l, -high[i + 3]), min(h, -low[i + 3])};
  }
};
struct Hull {
  int low[6], high[6];
  Hull() {
    fill_n(low, 6, 500);
    fill_n(high, 6, -500);
  }
  void add(int axis, int sign, int a, int b) {
    low[axis] = min(low[axis], a);
    high[axis] = max(high[axis], b);
    low[axis + 3] = min(low[axis + 3], sign == 1 ? a : -b);
    high[axis + 3] = max(high[axis + 3], sign == 1 ? b : -a);
  }
};
// Scan each possible winning magnitude. For |sum| <= 1 any nonzero
// loser has the opposite sign. At fixed w, loser sum lies in [w-1,w+1].
// Union the exact attainable extrema of each feature over these slices.
bool scan(const Box &x, int i, Hull *dest) {
  int j = (i + 1) % 3, k = (i + 2) % 3;
  bool found = false;
  for (int s : {-1, 1}) {
    auto [l, h] = x.range(i, s);
    auto [a, A] = x.range(j, -s);
    auto [b, B] = x.range(k, -s);
    if (a > A || b > B)
      continue;
    for (int w = l; w <= h; ++w) {
      int u = min(A, w - 1), v = min(B, w - 1);
      if (u < a || v < b || u + v < w - 1 || a + b > w + 1)
        continue;
      if (!dest)
        return true;
      dest->add(i, s, w, w);
      dest->add(j, -s, max(a, w - 1 - v), min(u, w + 1 - b));
      dest->add(k, -s, max(b, w - 1 - u), min(v, w + 1 - a));
      found = true;
    }
  }
  return found;
}
void terminal(const Box &x) {
  int ids[3], n = 0;
  for (int i = 0; i < 3; ++i)
    if (scan(x, i, nullptr))
      ids[n++] = i;
  if (n == 3)
    return;
  if (n < 2)
    throw runtime_error("constant leaf");
  Hull a, b;
  scan(x, ids[0], &a);
  scan(x, ids[1], &b);
  for (int i = 0; i < 6; ++i)
    if (a.high[i] < b.low[i] || b.high[i] < a.low[i])
      throw runtime_error("separating cut");
}
uint64_t leaves = 0, rows = 0;
void check(const Box &x, int d) {
  if (d == 1) {
    ++leaves;
    terminal(x);
    return;
  }
  int8_t piv[6];
  if (!cin.read(reinterpret_cast<char *>(piv), 6))
    throw runtime_error("truncated proof");
  ++rows;
  for (int j = 0; j < 6; ++j) {
    int t = piv[j];
    if (t < x.low[j] || t > x.high[j])
      throw runtime_error("outside box");
    Box hi = x, lo = x;
    hi.low[j] = t;
    lo.high[j] = t;
    check(hi, d - 1);
    check(lo, d - 1);
  }
}
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  int cap = stoi(argv[1]);
  if (cap != 42 && cap != 83)
    return 2;
  ios::sync_with_stdio(false);
  check(Box(cap), cap == 42 ? 7 : 8);
  if (cin.peek() != EOF)
    throw runtime_error("unused proof bytes");
  cout << "Verified K=" << cap << ", rows=" << rows
       << ", terminal checks=" << leaves << "\n";
}
