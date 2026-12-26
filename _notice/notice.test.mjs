// node --test _notice/*.test.mjs — 공고 화면 그리기 (PW-2255 · 정책 screen-homepage-notice.policy.md · 11-11 새 디자인 notice.js)
// 이 파일이 깨지면 notice-sync 예약 작업이 첫 단계에서 멈춰 운영 공고 사본이 안 올라간다(.github/workflows/notice-sync.yml).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { createRequire } from 'node:module';
const N = createRequire(import.meta.url)('../notice/notice.js');

const OPEN = '2999-12-31', ENDED = '2000-01-01';
const item = (no, over = {}) => ({ no, category: 'general', title: `공고 ${no}`, publishedAt: `2027-05-${String(no).padStart(2, '0')}T01:00:00.000Z`, periodEndsOn: OPEN, isCorrection: false, isCorrected: false, ...over });

test('0건이면 빈 상태 문구(정책 §4)', () => {
  const h = N.listHtml([], 1);
  assert.match(h, /아직 게시한 공고가 없습니다\./);
  assert.match(h, /공고가 생기면 이 페이지에 싣습니다\./);
});

test('목록 행은 공고 하나의 주소 /notice/<번호>/ 로 간다 — ?no= 주소에는 그 공고의 링크 미리보기가 없다(PW-2344)', () => {
  const h = N.listHtml([item(26), item(3)], 1);
  assert.match(h, /<a class="notice__row" href="\/notice\/26\/">/);
  assert.match(h, /<a class="notice__row" href="\/notice\/3\/">/);
  assert.doesNotMatch(h, /\?no=/);
  assert.equal(N.detailHref(7), '/notice/7/');
});

test('행 — 제N호 · 분류 · 정정 · 정정됨 · 게시일(KST) · 공고기간 종료', () => {
  const h = N.listHtml([item(1, { isCorrected: true, periodEndsOn: ENDED }), item(2, { isCorrection: true, category: 'settlement' })], 1);
  assert.match(h, /제1호.*일반공고.*공고 1.*정정됨.*2027\.05\.01.*공고기간 종료/s);
  assert.match(h, /제2호.*결산공고.*정정.*공고 2/s);
  assert.doesNotMatch(h.split('제1호')[0], /공고기간 종료/);
});

test('게시 시각 내림차순 · 같은 초면 번호 큰 것이 위(정책 §8 E10)', () => {
  const same = '2027-05-01T01:00:00.000Z';
  assert.deepEqual(N.sortItems([item(3, { publishedAt: same }), item(4, { publishedAt: same }), item(9)]).map((i) => i.no), [9, 4, 3]);
});

test('10건 넘으면 페이지 이동', () => {
  const items = Array.from({ length: 23 }, (_, i) => item(i + 1));
  assert.match(N.listHtml(items, 1), /aria-label="페이지"/);
  assert.doesNotMatch(N.listHtml(items.slice(0, 10), 1), /aria-label="페이지"/);
  assert.equal((N.listHtml(items, 3).match(/class="notice__row"/g) || []).length, 3);
});

test('본문 — 정정 관계 링크도 /notice/<번호>/ · 목록 버튼 · 글자 그대로', () => {
  const d = { no: 1, category: 'general', title: '<b>제목</b>', body: '첫 줄\nhttps://pivit.work <script>', publishedAt: '2027-01-05T01:00:00.000Z', periodEndsOn: ENDED, correctedBy: [{ no: 2 }, { no: 4 }] };
  const h = N.detailHtml(d, '/notice/?page=2');
  assert.match(h, /2027-01-05 10:00 \(KST\)/);
  assert.match(h, /이 공고는 정정되었습니다 — 정정 공고 <a href="\/notice\/2\/">제2호<\/a> · <a href="\/notice\/4\/">제4호<\/a>/);
  assert.match(h, /href="\/notice\/\?page=2">목록/);
  assert.match(h, /&lt;b&gt;제목&lt;\/b&gt;/);
  assert.match(h, /첫 줄\nhttps:\/\/pivit\.work &lt;script&gt;/);
  const c = N.detailHtml({ ...d, no: 2, correctedBy: undefined, corrects: { no: 1 }, attachment: { name: '제1기.pdf', size: 186000, url: '/notice/files/2/x.pdf' } }, '/notice/');
  assert.match(c, /<a href="\/notice\/1\/">제1호<\/a> 공고를 정정합니다\./);
  assert.match(c, /제1기\.pdf <span class="sz">PDF · 182KB/);
  assert.doesNotMatch(h + c, /\?no=/);
});

test('주소 → 화면 — 새 주소 /notice/<번호>/ 와 옛 링크 ?no=N 둘 다 본문', () => {
  assert.deepEqual(N.route('/notice/', ''), { view: 'list', page: null });
  assert.deepEqual(N.route('/notice/', '?page=2'), { view: 'list', page: '2' });
  assert.deepEqual(N.route('/notice/12/', ''), { view: 'detail', no: 12 });
  assert.deepEqual(N.route('/notice/', '?no=26'), { view: 'detail', no: 26 });
  assert.deepEqual(N.route('/notice/', '?no=0'), { view: 'missing' });
  assert.equal(N.TIMEOUT_MS, 10000);
});

test('없는 쪽 번호(마지막보다 큼 · 0 · 숫자 아님)는 1쪽 + 주소도 ?page=1 로 바꾼다(정책 §4) · 있는 쪽은 그대로', () => {
  for (const raw of ['99', '4', '0', 'abc', '-1', '']) assert.deepEqual(N.resolvePage(raw, 23), { page: 1, rewrite: true }, `?page=${raw}`);
  assert.deepEqual(N.resolvePage(null, 23), { page: 1, rewrite: false });
  for (const raw of ['1', '2', '3']) assert.deepEqual(N.resolvePage(raw, 23), { page: Number(raw), rewrite: false });
  assert.deepEqual(N.resolvePage('2', 0), { page: 1, rewrite: true });
});

/** 공고 23건인 목록을 그 주소로 연 것처럼 notice.js 를 돌린다 → 주소창에 바꿔 적은 주소들 · 그린 목록 */
async function openList(search) {
  const js = fs.readFileSync(new URL('../notice/notice.js', import.meta.url), 'utf8');
  const el = { '.legal__title': {}, '.notice__desc': {}, '.notice__body': { innerHTML: '' } };
  const rewrites = [];
  const items = Array.from({ length: 23 }, (_, i) => item(i + 1));
  vm.runInNewContext(js, {
    URL, URLSearchParams, AbortController, setTimeout, clearTimeout,
    document: { baseURI: 'https://pivit.work/notice/', getElementById: () => ({ querySelector: (s) => el[s] }), addEventListener() {} },
    window: { addEventListener() {} }, sessionStorage: { setItem() {}, getItem: () => null },
    location: { pathname: '/notice/', search }, history: { replaceState: (_s, _t, to) => rewrites.push(to) },
    fetch: async () => ({ status: 200, ok: true, json: async () => ({ items }) }),
  });
  for (let i = 0; i < 50 && !el['.notice__body'].innerHTML.includes('notice__row'); i++) await new Promise((r) => setTimeout(r, 5));
  return { rewrites, html: el['.notice__body'].innerHTML };
}

test('없는 쪽으로 들어오면 주소창이 /notice/?page=1 로 바뀌고 1쪽이 보인다 · 있는 쪽은 주소를 건드리지 않는다(TC-HOME-NOTICE-009)', async () => {
  for (const q of ['?page=99', '?page=0', '?page=abc']) {
    const r = await openList(q);
    assert.deepEqual(r.rewrites, ['/notice/?page=1'], q);
    assert.match(r.html, /제23호/, q);
  }
  for (const [q, first] of [['', /제23호/], ['?page=2', /제13호/]]) {
    const r = await openList(q);
    assert.deepEqual(r.rewrites, [], q);
    assert.match(r.html, first, q);
  }
});

/** 404.html 안에 적힌 스크립트를 그 주소에서 연 것처럼 돌린다 → 넘긴 주소 · 상자 내용(안 바꿨으면 null) */
function open404(pathname, listPage = null) {
  const html = fs.readFileSync(new URL('../404.html', import.meta.url), 'utf8');
  const out = { to: null, box: null };
  const parts = { '.legal__title': {}, '.notice__desc': {}, '.notice__body': { set innerHTML(v) { out.box = v; } } };
  const document = { documentElement: { classList: { remove() {} } }, getElementById: () => ({ querySelector: (s) => parts[s] }), addEventListener() {} };
  const sessionStorage = { getItem: () => listPage };
  const location = { pathname, replace: (to) => { out.to = to; } };
  for (const [, js] of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInNewContext(js, { document, location, sessionStorage });
  return { ...out, hidden: parts['.legal__title'].hidden === true && parts['.notice__desc'].hidden === true };
}

test('없는 주소 — /notice/ 밑의 숫자 아닌 주소는 «찾는 공고가 없습니다.» + [공고 목록으로](정책 §4 · TC-HOME-NOTICE-008)', () => {
  for (const p of ['/notice/abc', '/notice/abc/', '/notice/12ab', '/notice/0', '/notice/12/x']) {
    const r = open404(p);
    assert.match(r.box, /<b>찾는 공고가 없습니다\.<\/b><a class="notice__back" href="\/notice\/">공고 목록으로<\/a>/, p);
    assert.equal(r.hidden, true, p);
    assert.equal(r.to, null, p);
  }
});

test('없는 공고 화면의 [공고 목록으로]는 목록에서 보던 쪽으로 돌아간다(정책 §5) · 모르면 /notice/', () => {
  assert.match(open404('/notice/abc', '2').box, /href="\/notice\/\?page=2">공고 목록으로/);
  for (const p of [null, '1', '"><b>']) assert.match(open404('/notice/abc', p).box, /href="\/notice\/">공고 목록으로/);
});

test('없는 주소 — 번호 주소는 공고 화면으로 넘기고, 공고 밖 주소는 사이트 404 그대로', () => {
  assert.deepEqual(open404('/notice/9999'), { to: '/notice/?no=9999', box: null, hidden: false });
  for (const p of ['/xyz', '/noticeabc', '/okr/notice/abc']) assert.deepEqual(open404(p), { to: null, box: null, hidden: false }, p);
});

/** 없는 번호의 공고를 그 주소로 연 것처럼 notice.js 를 돌린다 → 그린 상자. listPage = 같은 탭이 기억하는 «보던 쪽»(새 탭이면 null) */
async function openMissing(location, listPage) {
  const js = fs.readFileSync(new URL('../notice/notice.js', import.meta.url), 'utf8');
  const el = { '.legal__title': {}, '.notice__desc': {}, '.notice__body': { innerHTML: '' } };
  vm.runInNewContext(js, {
    URL, URLSearchParams, AbortController, setTimeout, clearTimeout,
    document: { baseURI: 'https://pivit.work/notice/', getElementById: () => ({ querySelector: (s) => el[s] }), addEventListener() {} },
    window: { addEventListener() {} }, sessionStorage: { setItem() {}, getItem: () => listPage },
    location, history: { replaceState() {} }, fetch: async () => ({ status: 404, ok: false }),
  });
  for (let i = 0; i < 50 && !el['.notice__body'].innerHTML.includes('notice__back'); i++) await new Promise((r) => setTimeout(r, 5));
  return el['.notice__body'].innerHTML;
}

test('없는 번호의 공고(/notice/9999)에서도 [공고 목록으로]는 보던 쪽으로 돌아간다(정책 §5) · 1쪽을 봤거나 모르면 /notice/', async () => {
  for (const at of [{ pathname: '/notice/', search: '?no=9999' }, { pathname: '/notice/9999/', search: '' }]) {
    for (const [page, href] of [['2', '/notice/?page=2'], ['1', '/notice/'], [null, '/notice/']]) {
      assert.equal(await openMissing(at, page), `<div class="notice__empty"><b>찾는 공고가 없습니다.</b><a class="notice__back" href="${href}">공고 목록으로</a></div>`, `${at.pathname}${at.search} · ${page}`);
    }
  }
});

test('?no= 값이 공고 번호가 아니면(abc · 0 · 빈 값 · 열 자리) 목록이 아니라 «찾는 공고가 없습니다.»이고 보던 쪽으로 돌아간다(정책 §4 · §5)', async () => {
  for (const no of ['abc', '0', '', '1234567890']) {
    assert.deepEqual(N.route('/notice/', `?no=${no}`), { view: 'missing' }, no);
    assert.match(await openMissing({ pathname: '/notice/', search: `?no=${no}` }, '2'), /찾는 공고가 없습니다\.<\/b><a class="notice__back" href="\/notice\/\?page=2">/, no);
  }
});

test('뒤로 가기로 되살아난 2쪽 목록은 «보던 쪽»을 2로 다시 적는다(정책 §5)', async () => {
  const js = fs.readFileSync(new URL('../notice/notice.js', import.meta.url), 'utf8');
  const el = { '.legal__title': {}, '.notice__desc': {}, '.notice__body': { innerHTML: '' } };
  const on = {}, store = {};
  vm.runInNewContext(js, {
    URL, URLSearchParams, AbortController, setTimeout, clearTimeout,
    document: { baseURI: 'https://pivit.work/notice/', getElementById: () => ({ querySelector: (s) => el[s] }), addEventListener() {} },
    window: { addEventListener: (type, f) => { on[type] = f; } },
    sessionStorage: { setItem: (k, v) => { store[k] = v; }, getItem: (k) => store[k] ?? null },
    location: { pathname: '/notice/', search: '?page=2' }, history: { replaceState() {} },
    fetch: async () => ({ status: 200, ok: true, json: async () => ({ items: Array.from({ length: 23 }, (_, i) => item(i + 1)) }) }),
  });
  for (let i = 0; i < 50 && !store['notice.listPage']; i++) await new Promise((r) => setTimeout(r, 5));
  store['notice.listPage'] = '1';   // 푸터 「공고」로 연 1쪽이 적은 값
  const drawn = el['.notice__body'].innerHTML = '<그대로>';
  on.pageshow({ persisted: true });
  assert.equal(el['.notice__body'].innerHTML, drawn, '목록을 다시 그리지 않는다 — 키보드 초점이 남는다');
  assert.equal(store['notice.listPage'], '2');
});

test('2쪽에서 연 공고로 뒤로 가기 하면, 그사이 1쪽을 봤어도 [공고 목록으로]는 2쪽이다(정책 §5)', async () => {
  const js = fs.readFileSync(new URL('../notice/notice.js', import.meta.url), 'utf8');
  const visit = async (store, history) => {
    const el = { '.legal__title': {}, '.notice__desc': {}, '.notice__body': { innerHTML: '' } };
    vm.runInNewContext(js, {
      URL, URLSearchParams, AbortController, setTimeout, clearTimeout,
      document: { baseURI: 'https://pivit.work/notice/', getElementById: () => ({ querySelector: (q) => el[q] }), addEventListener() {} },
      window: { addEventListener() {} }, history,
      sessionStorage: { setItem: (k, v) => { store[k] = v; }, getItem: (k) => store[k] ?? null },
      location: { pathname: '/notice/', search: '?no=9999' }, fetch: async () => ({ status: 404, ok: false }),
    });
    for (let i = 0; i < 50 && !el['.notice__body'].innerHTML.includes('notice__back'); i++) await new Promise((r) => setTimeout(r, 5));
    return el['.notice__body'].innerHTML;
  };
  const store = { 'notice.listPage': '2' };
  const entry = { state: null, replaceState(state) { this.state = state; } };
  assert.match(await visit(store, entry), /href="\/notice\/\?page=2"/);
  store['notice.listPage'] = '1';
  assert.match(await visit(store, entry), /href="\/notice\/\?page=2"/);
  assert.equal(store['notice.listPage'], '2');
});
