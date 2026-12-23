# 매뉴얼의 「파일:줄」 인용을 적힌 때의 소스에서 지금 소스의 줄로 옮긴다(git diff 의 줄 대응) — 옮길 수 없는 것은 그대로 두고 목록으로
"""python3 tools/remap_manual_lines.py --since <커밋> [--apply] [-v]  (리포 뿌리에서, 소스를 커밋한 뒤)
<커밋> 은 인용이 모두 맞던 때(docs/manual/README.md 「문서 커버리지」 에 적혀 있다). 그 커밋(뒤에 더한 인용은 더한 커밋)의 소스와 HEAD 소스의
diff 로 줄을 옮긴다. 기본은 세기만, --apply 가 docs/manual 을 고친다(숫자만 바뀐다). -v 는 옮기지 못한 인용 목록. 고친 뒤 커밋하고 README 의 커밋을
그 커밋으로 바꾼다."""
import collections, functools, os, re, subprocess, sys
APPLY = "--apply" in sys.argv
SINCE = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else sys.exit(__doc__)
R1 = r'\d+(?:[-~–]\d+)?'
PAT = re.compile(r'(?P<f>[A-Za-z_][\w/.\-]*\.(?:py|sh)|(?<![\w/.\-])KooChainRun)(?P<q>`?):(?P<l>' + R1 + r'(?:,' + R1 + r')*)')
BARE = re.compile(r'(?<![\w.`/:])(?P<q>`?):(?P<l>\d{2,5}(?:[-~–]\d+)?(?:,' + R1 + r')*)(?![\w:])')
ANY = re.compile(PAT.pattern.replace("(?P<q>", "(?P<q1>").replace("(?P<l>", "(?P<l1>") + "|" + BARE.pattern + r'|(?P<n>[A-Za-z_][\w/.\-]*\.(?:py|sh))(?![\w:])')
def git(*a):
    r = subprocess.run(["git", *a], capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None
HEADF = [f for f in git("ls-files").splitlines() if (f.endswith((".py", ".sh")) or f == "KooChainRun") and not f.startswith(("Examples/", "KooAutoModeller/", "docs/"))]
byname = collections.defaultdict(list)
for f in HEADF: byname[os.path.basename(f)].append(f)
def resolve(name):
    c = [f for f in byname.get(os.path.basename(name), []) if f == name or f.endswith("/" + name)]
    return c[0] if len(c) == 1 else None
@functools.lru_cache(None)
def src(rev, path):
    t = git("show", f"{rev}:{path}")
    return None if t is None else t.split("\n")
@functools.lru_cache(None)
def hunks(rev, path):
    d = git("diff", "-U0", "--ignore-space-at-eol", rev, "HEAD", "--", path) or ""
    return [tuple(int(x) if x else 1 for x in m.groups()) for m in re.finditer(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', d, re.M)]
def move(rev, path, n):
    old, new = src(rev, path), src("HEAD", path)
    if old is None or new is None: return None, "소스 없음"
    if n > len(old): return None, "그때도 파일 밖"
    off = 0
    for o, oc, p, pc in hunks(rev, path):
        if oc == 0:
            if n <= o: break
            off += pc
        else:
            if n < o: break
            if n < o + oc:
                if oc == pc: return p + n - o, "바뀐 줄(같은 자리)"
                t = old[n-1].strip()
                hit = [i + 1 for i, x in enumerate(new) if x.strip() == t] if len(t) > 12 else []
                return (hit[0], "글로 찾음") if len(hit) == 1 else (None, "지워진 줄")
            off += pc - oc
    return n + off, "그대로"
def cites(t):
    return collections.Counter(m.group(0) for m in ANY.finditer(t) if not m.group("n"))
def birth(doc):
    """인용 글 → SINCE 뒤로 이 문서에 처음 든 커밋(끊기지 않고 지금까지 이어진 것). SINCE 에 이미 있던 인용은 SINCE."""
    first, alive = {}, None
    for r in (git("log", "--format=%H", f"{SINCE}..HEAD", "--", doc) or "").split() + [SINCE]:     # 새것 → 옛것
        t = git("show", f"{r}:{doc}")
        if t is None: break
        cur = set(cites(t)); alive = cur if alive is None else alive & cur
        for k in alive: first[k] = r
    return first
def idents(line):
    return set(re.findall(r'[A-Za-z_]\w{4,}', " ".join(re.findall(r'`([^`]+)`', ANY.sub(" ", line)))))
def near(rev, path, spec, ids):
    s = src(rev, path)
    if not s: return False
    a, *b = [int(x) for x in re.split(r'[-~–]', spec.split(",")[0])]
    body = "\n".join(s[max(0, a-4):(b[0] if b else a)+3])
    return any(re.search(r'\b%s\b' % re.escape(i), body) for i in ids)
def movespec(rev, path, spec):
    out, whys = [], []
    for part in spec.split(","):
        m = re.match(r'(\d+)(?:([-~–])(\d+))?$', part); n = int(m.group(1))
        a, why = move(rev, path, n)
        if a is None: return None, [why]
        whys.append(why); e = ""
        if m.group(3):
            z = int(m.group(3)); full = z
            b, _ = move(rev, path, full)
            if b is None or b < a: b = a + full - n
            e = m.group(2) + str(b)
        out.append(f"{a}{e}")
    return ",".join(out), whys
def main():
    stat, left, moved = collections.Counter(), [], 0
    for d, _, fs in os.walk("docs/manual"):
        for f in sorted(fs):
            if not f.endswith(".md"): continue
            doc = os.path.join(d, f)
            t = open(doc, encoding="utf-8", newline="").read()
            if not cites(t): continue
            bt = birth(doc); recent, new = [], []
            for line in t.split("\n"):
                ids, same = idents(line), None
                def rep(m):
                    nonlocal same
                    if m.group("n"):
                        p = resolve(m.group("n"))
                        if p: recent[:] = [p] + [x for x in recent if x != p]
                        return m.group(0)
                    named = bool(m.group("f")); spec = m.group("l1") if named else m.group("l"); r = bt.get(m.group(0))
                    if named:
                        path = resolve(m.group("f"))
                        if path: recent[:] = [path] + [x for x in recent if x != path]; same = path
                        else: same = None
                    else:
                        c = [x for x in recent[:4] if r and near(r, x, spec, ids)]
                        path = same or (c[0] if len(c) == 1 else None)
                    if not path or not r:
                        w = ("이름 있음" if named else "이름 없음") + " — 파일 못 정함"; stat[w] += 1; left.append((doc, m.group(0), w)); return m.group(0)
                    s, whys = movespec(r, path, spec)
                    if s is None:
                        stat[whys[0]] += 1; left.append((doc, m.group(0), whys[0] + " @" + r[:8])); return m.group(0)
                    for w in whys: stat[w] += 1
                    if s != spec: stat["옮긴 인용"] += 1
                    return m.group(0)[:-len(spec)] + s
                new.append(ANY.sub(rep, line))
            n = "\n".join(new)
            if APPLY and n != t: open(doc, "w", encoding="utf-8", newline="").write(n)
    print(dict(stat), "남은", len(left))
    if "-v" in sys.argv: print("\n".join("  " + " | ".join(x) for x in left))
if __name__ == "__main__": main()
