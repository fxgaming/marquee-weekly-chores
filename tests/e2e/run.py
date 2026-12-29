#!/usr/bin/env python3
"""Marquee weekly chores: user-path browser checks.

One command runs every journey in WebKit and Chromium at iPhone sizes:

    python3 tests/e2e/run.py

Options: --browser webkit|chromium|all, --only NAME[,NAME], --out DIR, --list.
Needs: pip install playwright && python3 -m playwright install webkit chromium
(on Linux also: python3 -m playwright install-deps webkit).
The clock is pinned per journey, so results do not depend on today's date.
"""
import argparse, base64, functools, http.server, json, os, re, subprocess, sys, threading, time, traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
KEY = "marquee_everett_chores_v2"
WED = "2026-12-30T12:00:00-08:00"          # Wednesday of the first tracked week (Dec 28)
WED_LATER = "2026-12-30T18:00:00-08:00"
NEXT_MON = "2027-01-04T09:00:00-08:00"     # Monday rollover
NEXT_WED = "2027-01-06T12:00:00-08:00"
PHONES = {"iphone-390": (390, 844), "iphone-440": (440, 956)}
# Keys a link or backup carried before this suite existed (first public release).
LEGACY_LINK_KEYS = ["schemaVersion", "weekStart", "goalPct", "dishesStartOwner", "assignments", "done",
                    "completedAt", "completedBy", "weeks", "custom", "savedAt"]
LEGACY_BACKUP_KEYS = ["version", "schemaVersion", "chores", "done", "completedAt", "completedBy", "collapsed",
                      "dayFilter", "personFilter", "me", "zoneFilter", "weekStart", "weeks", "followedWeek",
                      "dashOpen", "guideOpen", "zonesOpen", "goalPct", "dishesStartOwner", "prefReorgV1",
                      "scheduleOnceV1", "scheduleTrashV2", "history", "bannerDismissedFor", "savedAt"]
LEGACY_BUCKET_KEYS = ["done", "completedAt", "completedBy"]

SHARE_STUB = """
(() => {
  window.__shares = [];
  const share = function (d) {
    const rec = { title: d && d.title, url: d && d.url, files: [] };
    window.__shares.push(rec);
    const fs = (d && d.files) || [];
    return Promise.all(fs.map(f => f.arrayBuffer().then(b => {
      const u = new Uint8Array(b); let s = '';
      for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]);
      rec.files.push({ name: f.name, type: f.type, size: f.size, b64: btoa(s) });
    }))).then(() => { rec.ready = true; });
  };
  Object.defineProperty(navigator, 'share', { configurable: true, value: share });
  Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true });
})();
"""
NO_SHARE = """
Object.defineProperty(navigator, 'share', { configurable: true, value: undefined });
Object.defineProperty(navigator, 'canShare', { configurable: true, value: undefined });
"""
# Lets a journey make localStorage writes fail the way a full or blocked store does on iPhone.
FAILING_STORAGE = """
(() => {
  window.__failSave = false;
  const real = Storage.prototype.setItem;
  Storage.prototype.setItem = function (k, v) {
    if (window.__failSave) throw new DOMException('The quota has been exceeded.', 'QuotaExceededError');
    return real.call(this, k, v);
  };
})();
"""


class Check(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise Check(msg)


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def serve():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d/" % srv.server_port


def b64u_decode(s):
    s = s.replace("-", "+").replace("_", "/")
    return base64.b64decode(s + "=" * (-len(s) % 4)).decode("utf-8")


def b64u_encode(s):
    return base64.b64encode(s.encode("utf-8")).decode().replace("+", "-").replace("/", "_").rstrip("=")


def link_payload(url):
    return json.loads(b64u_decode(url.split("#sync=", 1)[1]))


def legacy_link(url):
    """Rewrite a sync link into the first-release shape: no swaps, no clear or reset marks."""
    p = link_payload(url)
    old = {k: p[k] for k in LEGACY_LINK_KEYS if k in p}
    old["weeks"] = {w: {k: b.get(k, {}) for k in LEGACY_BUCKET_KEYS} for w, b in (p.get("weeks") or {}).items()}
    return url.split("#sync=", 1)[0] + "#sync=" + b64u_encode(json.dumps(old))


class Phone:
    """One phone: its own browser context (own localStorage), pinned clock, stubbed share sheet."""

    def __init__(self, run, name, when=WED, share=True, failing_storage=False, service_workers="block"):
        self.run, self.name = run, name
        w, h = run.size
        self.ctx = run.browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=3, is_mobile=True,
                                           has_touch=True, timezone_id="America/Los_Angeles", locale="en-US",
                                           service_workers=service_workers, accept_downloads=True)
        self.ctx.clock.install(time=when)
        self.ctx.add_init_script(SHARE_STUB if share else NO_SHARE)
        if failing_storage:
            self.ctx.add_init_script(FAILING_STORAGE)
        self.errors = []
        self.page = self.ctx.new_page()
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: %s" % e))
        self.page.on("console", lambda m: self.errors.append("console: " + m.text) if m.type == "error" else None)
        # Native confirm/alert/prompt fail inside iPhone Home Screen apps, so any use is a bug.
        self.page.on("dialog", lambda d: (self.errors.append("native dialog: " + d.message), d.dismiss()))
        self.page.goto(run.url)
        self.page.wait_for_selector("[data-today-occ]")

    # --- user actions ---
    def tap(self, sel):
        loc = self.page.locator(sel).first
        loc.scroll_into_view_if_needed()
        loc.tap()

    def today_keys(self):
        return self.page.eval_on_selector_all("#todayCols [data-today-occ]", "els => els.map(e => e.dataset.todayOcc)")

    def toggle(self, key):
        self.tap('[data-today-occ="%s"]' % key)
        self.page.wait_for_timeout(120)

    def checked(self):
        return set(self.page.eval_on_selector_all('#todayCols [data-today-occ][aria-checked="true"]',
                                                  "els => els.map(e => e.dataset.todayOcc)"))

    def split(self):
        f = self.page.text_content("#heroFranTxt")
        s = self.page.text_content("#heroSofaTxt")
        n = lambda t: int(re.search(r"(\d+) min", t).group(1))
        return n(f), n(s)

    def stored(self):
        raw = self.page.evaluate("k => localStorage.getItem(k)", KEY)
        return json.loads(raw) if raw else None

    def share_link(self):
        self.page.evaluate("() => { window.__shares = []; }")
        self.tap("#syncBtn")
        self.page.wait_for_function("() => window.__shares.length > 0 && window.__shares[0].url")
        return self.page.evaluate("() => window.__shares[0].url")

    def open_link(self, url, button):
        self.page.goto(url)
        self.page.wait_for_selector("#syncOverlay:not([hidden])")
        self.tap(button)
        self.page.wait_for_selector("#syncOverlay", state="hidden")
        self.page.wait_for_timeout(150)

    def swap(self, fran_id=None, sofa_id=None, shot=None):
        self.tap("#choreSwapBtn")
        self.page.wait_for_selector("#swapOverlay:not([hidden])")
        pick = lambda who, cid: ('[data-swap-pick="%s"][data-swap-who="%s"]' % (cid, who)) if cid else '[data-swap-who="%s"]' % who
        self.tap(pick("Fran", fran_id))
        self.tap(pick("Sofa", sofa_id))
        self.page.wait_for_timeout(250)
        if shot:
            self.shot(shot)
        preview = self.page.text_content("#swapSplit") or ""
        self.tap("#swapDo")
        self.page.wait_for_timeout(200)
        return preview

    def set_time(self, when):
        self.ctx.clock.set_system_time(when)
        # Returning to a Home Screen app fires visibilitychange; the app rolls the week on it.
        self.page.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
        self.page.wait_for_timeout(200)

    def reload(self):
        self.page.reload()
        self.page.wait_for_selector("[data-today-occ]")

    def download(self, sel):
        with self.page.expect_download(timeout=8000) as d:
            self.tap(sel)
        path = d.value.path()
        with open(path, "rb") as fh:
            return d.value.suggested_filename, fh.read()

    def shot(self, name, full=False):
        path = os.path.join(self.run.out, "%s-%s-%s.png" % (self.run.browser_name, self.run.phone, name))
        self.page.screenshot(path=path, full_page=full)
        self.run.shots.append(path)

    def close(self):
        expect(not self.errors, "%s saw errors: %s" % (self.name, self.errors[:3]))
        self.ctx.close()


def pdf_pages(data):
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", data))


# ---------------- journeys ----------------
JOURNEYS = {}


def journey(fn):
    JOURNEYS[fn.__name__] = fn
    return fn


@journey
def check_off(run):
    a = Phone(run, "A")
    k = a.today_keys()[0]
    a.toggle(k)
    expect(k in a.checked(), "tap did not check %s" % k)
    expect(a.stored()["done"].get(k), "check-off not saved")
    a.reload()
    expect(k in a.checked(), "check-off lost on reload")
    a.toggle(k)
    expect(k not in a.checked(), "second tap did not uncheck")
    expect(not a.stored()["done"].get(k), "uncheck not saved")
    a.close()


@journey
def swap_and_undo(run):
    a = Phone(run, "A")
    expect(a.split() == (114, 113), "default split is %s, want 114/113" % (a.split(),))
    preview = a.swap(shot="swap-picker")
    nums = tuple(int(x) for x in re.findall(r"(\d+) min", preview)[:2]) if preview else ()
    after = a.split()
    expect(after != (114, 113) and sum(after) == 227, "swap did not move minutes: %s" % (after,))
    expect(not nums or nums == after, "picker preview %s does not match result %s" % (nums, after))
    a.shot("swap-done")
    a.tap("#swapClose")
    a.reload()
    expect(a.split() == after, "swap lost on reload")
    a.tap("#choreSwapBtn")
    a.page.wait_for_selector("#swapOverlay:not([hidden])")
    a.tap("#swapUndoBtn")
    a.page.wait_for_timeout(200)
    a.tap("#swapClose")
    expect(a.split() == (114, 113), "undo did not restore 114/113: %s" % (a.split(),))
    a.close()


@journey
def start_new_week(run):
    a = Phone(run, "A")
    ks = a.today_keys()[:2]
    for k in ks:
        a.toggle(k)
    a.swap()
    a.tap("#swapClose")
    a.tap("#resetBtn")
    a.page.wait_for_selector("#resetOverlay:not([hidden])")
    a.page.wait_for_timeout(250)
    a.shot("new-week-dialog")
    a.tap("#resetConfirm")
    a.page.wait_for_selector("#resetOverlay", state="hidden")
    expect(not a.checked(), "check-offs still shown after Start New Week: %s" % a.checked())
    expect(a.split() == (114, 113), "split not back to 114/113: %s" % (a.split(),))
    st = a.stored()
    hist = [h for h in st.get("history", []) if h.get("weekStart") == "2026-12-28"]
    expect(hist and hist[-1].get("doneCount") == 2, "history did not keep the 2 check-offs: %s" % hist)
    a.reload()
    expect(not a.checked(), "check-offs came back on reload")
    a.close()


@journey
def monday_rollover(run):
    a = Phone(run, "A")
    a.toggle(a.today_keys()[0])
    a.swap()
    a.tap("#swapClose")
    a.set_time(NEXT_MON)
    expect("Jan 4" in a.page.text_content("#weekLabel"), "week label did not roll: %s" % a.page.text_content("#weekLabel"))
    expect(not a.checked(), "new week starts with check-offs: %s" % a.checked())
    expect(a.split() == (114, 113), "Monday split not 114/113: %s" % (a.split(),))
    st = a.stored()
    expect(any(h.get("weekStart") == "2026-12-28" for h in st.get("history", [])), "last week not archived")
    expect((st.get("weeks", {}).get("2026-12-28") or {}).get("done"), "last week's check-offs not kept")
    a.close()


@journey
def sync_replace(run):
    a, b = Phone(run, "A"), Phone(run, "B")
    ks = a.today_keys()
    a.toggle(ks[0])
    a.swap()
    a.tap("#swapClose")
    b.toggle(ks[1])
    url = a.share_link()
    b.page.goto(url)
    b.page.wait_for_selector("#syncOverlay:not([hidden])")
    b.page.wait_for_timeout(250)
    b.shot("sync-dialog")
    b.tap("#syncReplace")
    b.page.wait_for_selector("#syncOverlay", state="hidden")
    expect(b.checked() == {ks[0]}, "Replace should match A exactly, got %s" % b.checked())
    expect(b.split() == a.split(), "Replace split %s != sender %s" % (b.split(), a.split()))
    a.close(); b.close()


@journey
def sync_merge_adds(run):
    a, b = Phone(run, "A"), Phone(run, "B")
    ks = a.today_keys()
    a.toggle(ks[0]); b.toggle(ks[1])
    url = a.share_link()
    b.open_link(url, "#syncMerge")
    expect(b.checked() == {ks[0], ks[1]}, "merge should union check-offs, got %s" % b.checked())
    c = Phone(run, "C")
    c.toggle(ks[2])
    c.open_link(legacy_link(url), "#syncMerge")
    expect(c.checked() == {ks[0], ks[2]}, "old-format link merge broke, got %s" % c.checked())
    a.close(); b.close(); c.close()


@journey
def merge_keeps_my_uncheck(run):
    """B unchecks a chore; A's link still has it checked. B's newer uncheck must win."""
    a, b = Phone(run, "A"), Phone(run, "B")
    k = a.today_keys()[0]
    a.toggle(k)
    b.open_link(a.share_link(), "#syncMerge")
    expect(k in b.checked(), "setup: merge did not bring the check-off")
    b.ctx.clock.fast_forward("01:00")
    b.toggle(k)
    expect(k not in b.checked(), "setup: uncheck failed")
    url = a.share_link()
    b.open_link(url, "#syncMerge")
    expect(k not in b.checked(), "unchecked chore came back from another phone's link")
    b.open_link(legacy_link(url), "#syncMerge")
    expect(k not in b.checked(), "unchecked chore came back from an old-format link")
    a.close(); b.close()


@journey
def merge_brings_their_uncheck(run):
    """A unchecks after B got the check-off. A's newer uncheck must reach B."""
    a, b = Phone(run, "A"), Phone(run, "B")
    k = a.today_keys()[0]
    a.toggle(k)
    b.open_link(a.share_link(), "#syncMerge")
    a.ctx.clock.fast_forward("01:00")
    a.toggle(k)
    b.open_link(a.share_link(), "#syncMerge")
    expect(k not in b.checked(), "the sender's uncheck did not reach the other phone")
    a.close(); b.close()


@journey
def merge_after_new_week(run):
    """B starts a new week; an older link from A must not refill it, but A's later check-offs still arrive."""
    a, b = Phone(run, "A"), Phone(run, "B")
    ks = a.today_keys()
    a.toggle(ks[0]); a.toggle(ks[1])
    old = a.share_link()
    b.open_link(old, "#syncMerge")
    b.ctx.clock.fast_forward("01:00")
    b.tap("#resetBtn"); b.page.wait_for_selector("#resetOverlay:not([hidden])"); b.tap("#resetConfirm")
    b.page.wait_for_selector("#resetOverlay", state="hidden")
    expect(not b.checked(), "setup: reset left check-offs")
    b.open_link(old, "#syncMerge")
    expect(not b.checked(), "check-offs cleared by Start New Week came back from an older link: %s" % b.checked())
    b.open_link(legacy_link(old), "#syncMerge")
    expect(not b.checked(), "check-offs came back from an old-format link: %s" % b.checked())
    a.ctx.clock.fast_forward("02:00")
    a.toggle(ks[2])
    b.open_link(a.share_link(), "#syncMerge")
    expect(b.checked() == {ks[2]}, "after B's reset only A's newer check-off should arrive, got %s" % b.checked())
    a.close(); b.close()


@journey
def merge_last_week_link(run):
    """After Monday rollover, a link from last week must not check off this week's chores."""
    a, b = Phone(run, "A"), Phone(run, "B")
    a.toggle(a.today_keys()[0])
    old = a.share_link()
    b.set_time(NEXT_MON)
    expect("Jan 4" in b.page.text_content("#weekLabel"), "setup: B did not roll over")
    b.open_link(old, "#syncMerge")
    expect("Jan 4" in b.page.text_content("#weekLabel"), "merge moved B off the live week")
    expect(not (b.stored().get("weeks", {}).get("2027-01-04") or {}).get("done"),
           "last week's check-offs landed in this week: %s" % b.stored().get("done"))
    expect((b.stored().get("weeks", {}).get("2026-12-28") or {}).get("done"), "last week's check-offs were dropped")
    a.close(); b.close()


@journey
def merge_while_viewing_past_week(run):
    """B is looking at last week when A's link arrives; this week's check-offs must land in this week only."""
    a, b = Phone(run, "A", when=NEXT_WED), Phone(run, "B", when=NEXT_WED)
    ks = a.today_keys()
    b.toggle(ks[0])
    b.tap("#prevWeekBtn")
    expect("Dec 28" in b.page.text_content("#weekLabel"), "setup: B is not on last week")
    a.toggle(ks[1])
    b.open_link(a.share_link(), "#syncMerge")
    weeks = b.stored().get("weeks", {})
    live = set(k for k, v in ((weeks.get("2027-01-04") or {}).get("done") or {}).items() if v)
    past = set(k for k, v in ((weeks.get("2026-12-28") or {}).get("done") or {}).items() if v)
    expect(live == {ks[0], ks[1]}, "this week should hold both check-offs, has %s" % live)
    expect(not past, "last week gained this week's check-offs: %s" % past)
    expect(b.checked() == {ks[0], ks[1]}, "Today's Tasks shows %s" % b.checked())
    a.close(); b.close()


@journey
def merge_empty_new_week(run):
    """QA repro 1: B has no check-offs and taps Start New Week. Merging B's link must not clear A's check-off."""
    a, b = Phone(run, "A"), Phone(run, "B")
    k = a.today_keys()[0]
    a.toggle(k)
    b.ctx.clock.fast_forward("00:10")
    b.tap("#resetBtn"); b.page.wait_for_selector("#resetOverlay:not([hidden])"); b.tap("#resetConfirm")
    b.page.wait_for_selector("#resetOverlay", state="hidden")
    a.ctx.clock.fast_forward("00:20")
    a.open_link(b.share_link(), "#syncMerge")
    expect(k in a.checked(), "an empty Start New Week on the other phone cleared A's check-off")
    expect(a.stored()["done"].get(k), "an empty Start New Week on the other phone cleared A's saved check-off")
    a.close(); b.close()


@journey
def merge_banner_new_week(run):
    """QA banner repro: B, with no check-offs this week, steps back and taps Save & keep split. A's check-off must survive."""
    a = Phone(run, "A", when="2027-01-04T08:00:00-08:00")
    b = Phone(run, "B", when="2027-01-04T09:00:00-08:00")
    a.page.click('#dayPills .pill[data-day="all"]')
    k = "kitchen_sink_dishes:Mon"
    a.tap('[data-occ="%s"]' % k); a.page.wait_for_timeout(120)
    expect(a.stored()["done"].get(k), "setup: A did not check Monday dishes")
    b.tap("#prevWeekBtn"); b.page.wait_for_timeout(300)
    expect(b.page.locator("#weekBanner").is_visible(), "setup: new-week banner not shown")
    b.tap("#weekBannerKeep"); b.page.wait_for_timeout(300)
    a.ctx.clock.fast_forward("02:00:00")
    link = b.share_link()
    a.page.goto(link)
    a.page.wait_for_selector("#syncOverlay:not([hidden])")
    text = a.page.inner_text("#syncOverlay")
    a.tap("#syncMerge")
    a.page.wait_for_selector("#syncOverlay", state="hidden")
    expect(a.stored()["done"].get(k), "the other phone's new-week banner button cleared A's Monday dishes check-off")
    expect("keeps every check-off" not in text, "sync dialog still promises to keep every check-off")
    expect("will remove" not in text, "dialog predicts a removal although nothing will be removed: %s" % text)
    a.close(); b.close()


@journey
def merge_reset_keeps_earlier_uncheck(run):
    """A unchecks a chore, then starts a new week. The earlier uncheck must still beat B's older check-off."""
    a, b = Phone(run, "A"), Phone(run, "B")
    ks = a.today_keys()
    b.toggle(ks[0]); b.toggle(ks[1])
    a.open_link(b.share_link(), "#syncMerge")
    a.ctx.clock.fast_forward("00:30")
    a.toggle(ks[0])
    expect(ks[0] not in a.checked(), "setup: uncheck failed")
    a.ctx.clock.fast_forward("00:30")
    a.tap("#resetBtn"); a.page.wait_for_selector("#resetOverlay:not([hidden])"); a.tap("#resetConfirm")
    a.page.wait_for_selector("#resetOverlay", state="hidden")
    a.open_link(b.share_link(), "#syncMerge")
    expect(not a.checked(), "an older check-off came back after uncheck + Start New Week: %s" % a.checked())
    a.close(); b.close()


def dialog_text(phone, url):
    phone.page.goto(url)
    phone.page.wait_for_selector("#syncOverlay:not([hidden])")
    phone.page.wait_for_timeout(250)
    return phone.page.inner_text("#syncOverlay")


@journey
def merge_dialog_removal_count(run):
    """The sync dialog says how many of this phone's check-offs Smart Merge will remove, matching the result."""
    a, b = Phone(run, "A"), Phone(run, "B")
    ks = a.today_keys()
    expect(len(ks) >= 3, "setup: need three chores today")
    for k in ks[:3]:
        a.toggle(k)
    b.open_link(a.share_link(), "#syncMerge")
    b.ctx.clock.fast_forward("01:00")
    b.toggle(ks[0])  # B unchecks one
    b.tap("#resetBtn"); b.page.wait_for_selector("#resetOverlay:not([hidden])"); b.tap("#resetConfirm")
    b.page.wait_for_selector("#resetOverlay", state="hidden")
    link = b.share_link()
    before = a.checked()
    text = dialog_text(a, link)
    expect("keeps every check-off" not in text, "sync dialog still promises to keep every check-off")
    expect("will remove 3 check-offs" in text, "dialog should say it will remove 3 check-offs: %s" % text)
    a.shot("sync-dialog-removal-count")
    a.tap("#syncMerge")
    a.page.wait_for_selector("#syncOverlay", state="hidden")
    removed = before - a.checked()
    expect(len(removed) == 3, "merge removed %d check-offs, dialog said 3" % len(removed))
    # Singular wording, and no removal sentence when nothing is removed.
    c, d = Phone(run, "C"), Phone(run, "D")
    c.toggle(ks[0])
    d.open_link(c.share_link(), "#syncMerge")
    d.ctx.clock.fast_forward("01:00")
    d.toggle(ks[0])
    text = dialog_text(c, d.share_link())
    expect("will remove 1 check-off" in text and "1 check-offs" not in text, "singular removal count missing: %s" % text)
    c.tap("#syncDismiss")
    e = Phone(run, "E")
    e.toggle(ks[1])  # a plain check-off from another phone adds, it removes nothing
    text = dialog_text(c, e.share_link())
    expect("will remove" not in text, "dialog predicts a removal for a merge that removes nothing: %s" % text)
    a.close(); b.close(); c.close(); d.close(); e.close()


@journey
def backup_import(run):
    a = Phone(run, "A")
    ks = a.today_keys()
    a.toggle(ks[0]); a.toggle(ks[1])
    a.swap()
    a.tap("#swapClose")
    name, data = a.download("#exportBtn")
    expect(name.endswith(".json"), "backup name %s" % name)
    backup = json.loads(data)
    path = os.path.join(run.out, "%s-%s-backup.json" % (run.browser_name, run.phone))
    with open(path, "wb") as fh:
        fh.write(data)
    b = Phone(run, "B")
    b.page.locator("#importFile").set_input_files(path)
    b.page.wait_for_timeout(300)
    expect(b.checked() == {ks[0], ks[1]}, "import lost check-offs: %s" % b.checked())
    expect(b.split() == a.split(), "import lost swaps: %s vs %s" % (b.split(), a.split()))
    old = {k: backup[k] for k in LEGACY_BACKUP_KEYS if k in backup}
    old["weeks"] = {w: {k: v.get(k, {}) for k in LEGACY_BUCKET_KEYS} for w, v in backup.get("weeks", {}).items()}
    old_path = os.path.join(run.out, "%s-%s-backup-legacy.json" % (run.browser_name, run.phone))
    with open(old_path, "w") as fh:
        json.dump(old, fh)
    c = Phone(run, "C")
    c.page.locator("#importFile").set_input_files(old_path)
    c.page.wait_for_timeout(300)
    expect(c.checked() == {ks[0], ks[1]}, "old backup lost check-offs: %s" % c.checked())
    expect(c.split() == (114, 113), "old backup should load the default split: %s" % (c.split(),))
    a.close(); b.close(); c.close()


@journey
def pdf_save(run):
    a = Phone(run, "A")
    a.toggle(a.today_keys()[0])
    a.tap("#pdfBtn")
    a.page.wait_for_function("() => window.__shares.length && window.__shares[0].ready")
    f = a.page.evaluate("() => window.__shares[0].files[0]")
    expect(f and f["type"] == "application/pdf" and f["name"].endswith(".pdf"), "share sheet got %s" % (f and f["name"]))
    data = base64.b64decode(f["b64"])
    expect(data[:5] == b"%PDF-" and pdf_pages(data) == 1, "shared file is not a one-page PDF")
    with open(os.path.join(run.out, "%s-%s-week.pdf" % (run.browser_name, run.phone)), "wb") as fh:
        fh.write(data)
    a.close()
    b = Phone(run, "B", share=False)
    b.tap("#pdfBtn")
    b.page.wait_for_selector("#pdfOverlay:not([hidden])")
    name, data = b.download("#pdfDownload")
    expect(name.endswith(".pdf") and data[:5] == b"%PDF-" and pdf_pages(data) == 1, "download fallback is not a one-page PDF")
    b.close()


@journey
def save_failure_warning(run):
    a = Phone(run, "A", failing_storage=True)
    ks = a.today_keys()
    expect(not a.page.is_visible("#saveWarn"), "warning shown while saving works")
    a.page.evaluate("() => { window.__failSave = true; }")
    a.toggle(ks[0])
    try:
        a.page.wait_for_selector("#saveWarn:not([hidden])", timeout=3000)
    except Exception:
        raise Check("no warning appeared when saving failed")
    a.shot("save-warning")
    a.toggle(ks[1])
    expect({ks[0], ks[1]} <= a.checked(), "app stopped responding while storage fails")
    name, data = a.download("#saveWarnBackup")
    done = json.loads(data).get("done", {})
    expect(done.get(ks[0]) and done.get(ks[1]), "backup is missing unsaved check-offs: %s" % list(done))
    a.page.evaluate("() => { window.__failSave = false; }")
    a.toggle(ks[2])
    a.page.wait_for_selector("#saveWarn", state="hidden", timeout=3000)
    a.reload()
    expect({ks[0], ks[1], ks[2]} <= a.checked(), "check-offs not saved once storage recovered")
    a.close()


@journey
def sync_link_length(run):
    """A busy week (12 check-offs, 4 unchecks, a swap) must still fit in a shareable link."""
    a = Phone(run, "A")
    ks = a.today_keys()
    for k in ks[:6]:
        a.toggle(k)
    for k in ks[:4]:
        a.toggle(k)
    for k in ks[:4]:
        a.toggle(k)
    a.swap(); a.tap("#swapClose")
    n = len(a.share_link())
    run.metrics["sync_link_chars"] = n
    expect(n < 8000, "sync link is %d chars" % n)
    a.close()


@journey
def offline_cache(run):
    """The service worker caches the app for offline use and never caches the test suite."""
    a = Phone(run, "A", service_workers="allow")
    a.page.wait_for_function("() => navigator.serviceWorker && navigator.serviceWorker.controller", timeout=10000)
    a.page.evaluate("() => fetch('tests/e2e/run.py').then(r => r.text())")
    a.page.wait_for_timeout(300)
    cached = a.page.evaluate("""async () => {
      const out = [];
      for (const k of await caches.keys()) for (const r of await (await caches.open(k)).keys()) out.push(k + ' ' + new URL(r.url).pathname);
      return out; }""")
    expect(any(c.endswith("/index.html") for c in cached), "app shell not cached: %s" % cached)
    expect(not any("/tests/" in c for c in cached), "test files cached: %s" % [c for c in cached if "/tests/" in c])
    expect(len({c.split(" ")[0] for c in cached}) == 1, "old caches not cleared: %s" % sorted({c.split(" ")[0] for c in cached}))
    a.close()


SMOKE = ["check_off", "swap_and_undo", "start_new_week", "save_failure_warning"]


class Run:
    def __init__(self, browser, browser_name, phone, url, out):
        self.browser, self.browser_name, self.phone, self.url, self.out = browser, browser_name, phone, url, out
        self.size = PHONES[phone]
        self.shots, self.metrics = [], {}


def run_browser(name, only, out):
    from playwright.sync_api import sync_playwright
    srv, url = serve()
    results = []
    with sync_playwright() as p:
        browser = getattr(p, name).launch()
        plan = [("iphone-390", j) for j in JOURNEYS] + [("iphone-440", j) for j in SMOKE]
        for phone, j in plan:
            if only and j not in only:
                continue
            run = Run(browser, name, phone, url, out)
            t0 = time.time()
            try:
                JOURNEYS[j](run)
                status, err = "PASS", ""
            except Exception as e:  # a failed journey must not stop the rest
                status, err = "FAIL", (str(e) if isinstance(e, Check) else traceback.format_exc(limit=3))
            ms = int((time.time() - t0) * 1000)
            results.append({"browser": name, "phone": phone, "journey": j, "status": status, "ms": ms,
                            "error": err, "metrics": run.metrics, "shots": run.shots})
            print("%-4s %-8s %-10s %-26s %6d ms %s" % (status, name, phone, j, ms, err.splitlines()[0] if err else ""), flush=True)
        browser.close()
    srv.shutdown()
    return results


def doctor():
    """Read-only: can this machine drive the app? Prints one line per check."""
    import urllib.request
    ok = True
    srv, url = serve()
    for path, needle in [("", b"id=\"todayCols\""), ("sw.js", b"var CACHE")]:
        body = urllib.request.urlopen(url + path).read()
        good = needle in body
        ok &= good
        print("%-4s served %s from %s" % ("ok" if good else "FAIL", path or "index.html", ROOT))
    srv.shutdown()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            for name in ["webkit", "chromium"]:
                try:
                    b = getattr(p, name).launch(); print("ok   %s %s" % (name, b.version)); b.close()
                except Exception as e:
                    ok = False; print("FAIL %s: %s" % (name, str(e).splitlines()[0]))
    except ImportError:
        ok = False; print("FAIL playwright not installed: pip install playwright")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="all", choices=["all", "webkit", "chromium"])
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default=os.path.join(HERE, "artifacts"))
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--json", default="")
    ap.add_argument("--doctor", action="store_true", help="check the toolchain and the served app, then exit")
    a = ap.parse_args()
    if a.list:
        print("\n".join(JOURNEYS)); return 0
    if a.doctor:
        return doctor()
    os.makedirs(a.out, exist_ok=True)
    only = [x for x in a.only.split(",") if x]
    t0 = time.time()
    if a.browser == "all":
        # One process per browser, in parallel; each writes its own JSON.
        procs = []
        for b in ["webkit", "chromium"]:
            jp = os.path.join(a.out, "results-%s.json" % b)
            cmd = [sys.executable, __file__, "--browser", b, "--out", a.out, "--json", jp] + (["--only", a.only] if a.only else [])
            procs.append((b, jp, subprocess.Popen(cmd)))
        results = []
        for b, jp, pr in procs:
            pr.wait()
            if os.path.exists(jp):
                results += json.load(open(jp))
            else:
                results.append({"browser": b, "journey": "(runner)", "status": "FAIL", "ms": 0, "error": "runner crashed", "phone": ""})
    else:
        results = run_browser(a.browser, only, a.out)
        if a.json:
            json.dump(results, open(a.json, "w"), indent=1)
            return 0 if all(r["status"] == "PASS" for r in results) else 1
    wall = time.time() - t0
    print("\nSummary (wall %.1fs)" % wall)
    for b in sorted({r["browser"] for r in results}):
        rs = [r for r in results if r["browser"] == b]
        print("  %-8s %d/%d pass, %.1fs of journeys" % (b, sum(r["status"] == "PASS" for r in rs), len(rs), sum(r["ms"] for r in rs) / 1000))
    json.dump(results, open(os.path.join(a.out, "results.json"), "w"), indent=1)
    bad = [r for r in results if r["status"] != "PASS"]
    for r in bad:
        print("  FAIL %s %s %s: %s" % (r["browser"], r.get("phone"), r["journey"], (r["error"] or "").splitlines()[0]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
