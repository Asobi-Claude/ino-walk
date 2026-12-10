// 記録は端末の IndexedDB にだけ置く。
// shortcut: 全部を1つの値として丸ごと読み書きする。何十年分でも数百KBなので、遅くなったら日ごとの store に分ける
const open = () => new Promise((resolve, reject) => {
  const r = indexedDB.open('ino-walk', 1);
  r.onupgradeneeded = () => r.result.createObjectStore('kv');
  r.onsuccess = () => resolve(r.result);
  r.onerror = () => reject(r.error);
});

async function tx(mode, fn) {
  const db = await open();
  return new Promise((resolve, reject) => {
    const t = db.transaction('kv', mode), req = fn(t.objectStore('kv'));
    t.oncomplete = () => { db.close(); resolve(req.result); };
    t.onerror = () => { db.close(); reject(t.error); };
  });
}

export const load = () => tx('readonly', s => s.get('state'));
export const save = state => tx('readwrite', s => s.put(state, 'state'));
