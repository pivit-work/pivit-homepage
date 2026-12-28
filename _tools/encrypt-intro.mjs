#!/usr/bin/env node
/* /intro/ 의 소개 영상 세 편(admin · lead · member)을 암호화한다 — 비밀번호를 아는 사람만 브라우저에서 풀어 본다.

   GitHub Pages 에는 서버 쪽 비밀번호가 없고 이 저장소는 공개라, 영상 파일 자체를 잠가서 올린다.
     · 영상은 임의 열쇠(AES-256-GCM) 하나로 잠가 intro/<내용 해시>.bin 에 쓴다. iv 는 영상마다 다르다
     · 그 열쇠를 비밀번호로 만든 열쇠(PBKDF2-SHA256 + 임의 salt)로 한 번 더 잠가 intro/index.html 의 #lock 에 적는다
       → 화면은 영상을 받기 전에 비밀번호가 맞는지 안다
   세 편을 모두 넘기면 열쇠 · salt 를 새로 만든다(비밀번호를 바꿀 때는 꼭 세 편을 모두 넘긴다).
   한두 편만 넘기면 지금 비밀번호로 열쇠를 꺼내 그 편만 다시 잠근다. #lock 이 가리키지 않는 .bin 은 지운다.
   🔴 잠그기 전 영상과 비밀번호는 이 저장소에 두지 않는다. 비밀번호는 표준 입력으로만 받는다.
      잠근 파일은 누구나 받아 두고 맞혀 볼 수 있으니 짧은 비밀번호(글자 12개 미만)는 거절한다.

   <비밀번호를 내보내는 명령> | node _tools/encrypt-intro.mjs admin=<영상.mp4> lead=<영상.mp4> member=<영상.mp4>
*/
import { readFileSync, writeFileSync, readdirSync, unlinkSync } from 'node:fs';
import { createHash, webcrypto as crypto } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { dirname, join, resolve } from 'node:path';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const DIR = join(ROOT, 'intro'), PAGE = join(DIR, 'index.html');
const ITERATIONS = 1_000_000;
const ROLES = ['admin', 'lead', 'member'];
const LOCK = /(<script type="application\/json" id="lock">)([^<]*)(<\/script>)/;
const stop = (text, code = 2) => { console.error(text); process.exit(code); };

const given = process.argv.slice(2).map((a) => a.split(/=(.*)/s));
if (!given.length || given.some(([r, f]) => !ROLES.includes(r) || !f)) stop('쓰는 법: <비밀번호를 내보내는 명령> | node _tools/encrypt-intro.mjs admin=<영상.mp4> lead=<영상.mp4> member=<영상.mp4>');
const src = Object.fromEntries(given.map(([r, f]) => [r, resolve(f)]));
if (Object.values(src).some((f) => f.startsWith(ROOT + '/'))) stop('잠그기 전 영상이 공개 저장소 폴더 안에 있다 — 밖으로 옮기고 다시 돌린다');

/* 화면(intro/index.html)의 norm 과 같아야 한다 — 띄어쓰기 · 붙임표 · 대소문자는 가리지 않는다 */
const norm = (s) => s.normalize('NFKC').replace(/[\s-]+/g, '').toLowerCase();
const password = norm(readFileSync(0, 'utf8'));
if ([...password].length < 12) stop('비밀번호가 짧다 — 띄어쓰기와 붙임표를 빼고 12글자 이상이어야 한다');

const html = readFileSync(PAGE, 'utf8'), found = html.match(LOCK);
if (!found) stop('intro/index.html 에 #lock 자리가 없다', 1);

const b64 = (u8) => Buffer.from(u8).toString('base64');
const rand = (n) => crypto.getRandomValues(new Uint8Array(n));
const seal = async (key, iv, data) => new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, data));
const wrapKey = async (salt, iterations) => crypto.subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations },
  await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveKey']),
  { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
/* mp4 의 mvhd 상자에서 길이(초)를 읽는다 — 화면이 역할 칸에 적는다 */
const seconds = (mp4) => {
  const at = mp4.indexOf('mvhd') + 4;
  if (at < 4) stop('영상 길이를 읽지 못했다 — mp4 가 맞는지 본다', 1);
  return mp4[at] === 1 ? Number(mp4.readBigUInt64BE(at + 24)) / mp4.readUInt32BE(at + 20) : mp4.readUInt32BE(at + 16) / mp4.readUInt32BE(at + 12);
};

let lock = JSON.parse(found[2]), contentRaw;
if (ROLES.every((r) => src[r])) {
  const salt = rand(16), wrapIv = rand(12);
  contentRaw = rand(32);
  lock = { iterations: ITERATIONS, salt: b64(salt), wrapIv: b64(wrapIv), wrapped: b64(await seal(await wrapKey(salt, ITERATIONS), wrapIv, contentRaw)), videos: {} };
} else {
  if (!lock.videos) stop('지금 #lock 에 세 편이 없다 — 세 편을 모두 넘긴다');
  const key = await wrapKey(Buffer.from(lock.salt, 'base64'), lock.iterations);
  contentRaw = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: Buffer.from(lock.wrapIv, 'base64') }, key, Buffer.from(lock.wrapped, 'base64'))
    .catch(() => stop('비밀번호가 지금 페이지의 것과 다르다 — 바꾸려면 세 편을 모두 넘긴다'));
}
const contentKey = await crypto.subtle.importKey('raw', contentRaw, 'AES-GCM', false, ['encrypt']);

for (const r of ROLES) {
  if (!src[r]) continue;
  const mp4 = readFileSync(src[r]), iv = rand(12), sealed = await seal(contentKey, iv, mp4);
  const file = createHash('sha256').update(sealed).digest('hex').slice(0, 12) + '.bin';
  writeFileSync(join(DIR, file), sealed);
  lock.videos[r] = { iv: b64(iv), file, size: sealed.length, sec: +seconds(mp4).toFixed(1) };
  console.log(`${r} · intro/${file} · ${sealed.length} 바이트 · ${lock.videos[r].sec}초`);
}
const keep = ROLES.map((r) => lock.videos[r].file);
for (const f of readdirSync(DIR)) if (f.endsWith('.bin') && !keep.includes(f)) unlinkSync(join(DIR, f));
writeFileSync(PAGE, html.replace(LOCK, (_, a, _old, z) => a + JSON.stringify(lock) + z));
