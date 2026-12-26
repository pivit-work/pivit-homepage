#!/usr/bin/env node
/* /intro/ 의 소개 영상을 암호화한다 — 비밀번호를 아는 사람만 브라우저에서 풀어 본다.

   GitHub Pages 에는 서버 쪽 비밀번호가 없고 이 저장소는 공개라, 영상 파일 자체를 잠가서 올린다.
     · 영상은 임의 열쇠(AES-256-GCM)로 잠가 intro/<내용 해시>.bin 에 쓴다
     · 그 열쇠를 비밀번호로 만든 열쇠(PBKDF2-SHA256 + 임의 salt)로 한 번 더 잠가 intro/index.html 의 #lock 에 적는다
       → 화면은 32MB 를 받기 전에 비밀번호가 맞는지 안다
   비밀번호나 영상을 바꿀 때 다시 돌린다. 돌릴 때마다 열쇠 · salt 가 새로 만들어지고 옛 .bin 은 지운다.
   🔴 잠그기 전 영상과 비밀번호는 이 저장소에 두지 않는다. 비밀번호는 표준 입력으로만 받는다.
      잠근 파일은 누구나 받아 두고 맞혀 볼 수 있으니 짧은 비밀번호(글자 12개 미만)는 거절한다.

   <비밀번호를 내보내는 명령> | node _tools/encrypt-intro.mjs <영상.mp4>
*/
import { readFileSync, writeFileSync, readdirSync, unlinkSync } from 'node:fs';
import { createHash, webcrypto as crypto } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { dirname, join, resolve } from 'node:path';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const DIR = join(ROOT, 'intro'), PAGE = join(DIR, 'index.html');
const ITERATIONS = 1_000_000;
const LOCK = /(<script type="application\/json" id="lock">)[^<]*(<\/script>)/;

const src = process.argv[2] && resolve(process.argv[2]);
if (!src) { console.error('쓰는 법: <비밀번호를 내보내는 명령> | node _tools/encrypt-intro.mjs <영상.mp4>'); process.exit(2); }
if (src.startsWith(ROOT + '/')) { console.error('잠그기 전 영상이 공개 저장소 폴더 안에 있다 — 밖으로 옮기고 다시 돌린다'); process.exit(2); }

/* 화면(intro/index.html)의 norm 과 같아야 한다 — 띄어쓰기 · 붙임표 · 대소문자는 가리지 않는다 */
const norm = (s) => s.normalize('NFKC').replace(/[\s-]+/g, '').toLowerCase();
const password = norm(readFileSync(0, 'utf8'));
if ([...password].length < 12) { console.error('비밀번호가 짧다 — 띄어쓰기와 붙임표를 빼고 12글자 이상이어야 한다'); process.exit(2); }

const html = readFileSync(PAGE, 'utf8');
if (!LOCK.test(html)) { console.error('intro/index.html 에 #lock 자리가 없다'); process.exit(1); }

const b64 = (u8) => Buffer.from(u8).toString('base64');
const rand = (n) => crypto.getRandomValues(new Uint8Array(n));
const seal = async (key, iv, data) => new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, data));

const contentRaw = rand(32), salt = rand(16), wrapIv = rand(12), iv = rand(12);
const contentKey = await crypto.subtle.importKey('raw', contentRaw, 'AES-GCM', false, ['encrypt']);
const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveKey']);
const wrapKey = await crypto.subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: ITERATIONS }, base,
  { name: 'AES-GCM', length: 256 }, false, ['encrypt']);

const sealed = await seal(contentKey, iv, readFileSync(src));
const file = createHash('sha256').update(sealed).digest('hex').slice(0, 12) + '.bin';
const lock = { iterations: ITERATIONS, salt: b64(salt), wrapIv: b64(wrapIv), wrapped: b64(await seal(wrapKey, wrapIv, contentRaw)),
  iv: b64(iv), file, size: sealed.length };

for (const f of readdirSync(DIR)) if (f.endsWith('.bin')) unlinkSync(join(DIR, f));
writeFileSync(join(DIR, file), sealed);
writeFileSync(PAGE, html.replace(LOCK, (_, a, z) => a + JSON.stringify(lock) + z));
console.log(`intro/${file} · ${sealed.length} 바이트`);
