// Kanal Paneli — sade JS, dış kütüphane yok.
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const main = $('#main');
let K = localStorage.getItem('kanal');

const DURUM_AD = {fikir: 'Fikir', senaryo: 'Senaryo', uretildi: 'Üretildi', yuklemeye_hazir: 'Yüklemeye hazır',
  yuklendi: 'Planlandı', yayinlandi: 'Yayınlandı'};
const ETIKET_AD = {kanca: 'Kanca', tempo: 'Tempo', gorsel: 'Görsel', ses: 'Ses'};
const GUN_AD = ['Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz'];

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const rozet = d => `<span class="rozet r-${d}">${DURUM_AD[d] || d}</span>`;
const enc = encodeURIComponent;
const tarihTR = s => s ? new Date(s).toLocaleDateString('tr-TR', {day: 'numeric', month: 'short'}) : '';
const isoGun = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const baslik = (h1, alt = '', sag = '', geri = '') =>
  `${geri}<div class="baslik"><div><h1>${h1}</h1>${alt ? `<p>${alt}</p>` : ''}</div><div class="satir">${sag}</div></div>`;
const CLAUDE = '<span class="yildizcik">✦</span>';

async function api(path, opts = {}) {
  const o = {...opts};
  if (o.json !== undefined) {
    o.method = o.method || 'POST';
    o.headers = {'Content-Type': 'application/json'};
    o.body = JSON.stringify(o.json);
    delete o.json;
  }
  const r = await fetch(path, o);
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.detail || r.statusText);
  return d;
}
const kapi = (p, o) => api(`/api/${enc(K)}${p}`, o);

function toast(msg, hata) {
  const d = document.createElement('div');
  d.textContent = msg;
  if (hata) d.className = 'hata';
  $('#toast').appendChild(d);
  setTimeout(() => d.remove(), hata ? 7000 : 3000);
}
async function dene(fn) {
  try { return await fn(); } catch (e) { toast(e.message, true); }
}
function modal(html) { $('#modalKutu').innerHTML = html; $('#modal').classList.remove('gizli'); }
function modalKapat() { $('#modal').classList.add('gizli'); }

// ------------------------------------------------------------ tema
function temaAyarla(t) {
  document.documentElement.dataset.tema = t;
  localStorage.setItem('tema', t);
  $$('#tema button').forEach(b => b.classList.toggle('secili', b.dataset.tema === t));
}
$$('#tema button').forEach(b => b.onclick = () => temaAyarla(b.dataset.tema));
temaAyarla(document.documentElement.dataset.tema);

// ------------------------------------------------------------ Claude ajanları (ortak)
const AJAN = {aktif: null, sira: [], izle: null, claude: true};
async function ajanCalistir(aid, {video = null, girdi = ''} = {}) {
  const j = await kapi('/ajan/' + aid, {json: {video, girdi}});
  if (j.durum === 'sirada') {
    toast(`Sıraya alındı: ${j.ad} (${j.sira}. sırada). Öndeki iş bitince kendiliğinden başlayacak.`);
    AJAN.sira = [...AJAN.sira, j];
  } else {
    toast(`Claude başladı: ${j.ad}. Bitince haber vereceğim; bu arada panelde gezebilirsin.`);
    AJAN.aktif = j;
  }
  ajanGostergesi(); ajanIzle();
  return j;
}
function ajanIzle() {
  if (AJAN.izle) return;
  AJAN.izle = setInterval(async () => {
    const d = await api('/api/ajanlar').catch(() => null);
    if (!d) return;
    const onceki = AJAN.aktif;
    AJAN.aktif = d.aktif; AJAN.sira = d.sira || []; ajanGostergesi();
    if (onceki && onceki.id !== d.aktif?.id) {
      const j = (await kapi('/ajan-isler').catch(() => [])).find(x => x.id === onceki.id);
      if (j) toast(j.durum === 'bitti' ? `✓ ${j.ad} bitti` : `${j.ad}: ${j.uyari || 'hata oluştu'} (ayrıntı: Claude ajanları)`, j.durum !== 'bitti');
      yonlendir(true);
    }
    if (!d.aktif && !AJAN.sira.length) { clearInterval(AJAN.izle); AJAN.izle = null; }
  }, 4000);
}
function ajanGostergesi() {
  const el = $('#ajanDurum'), a = AJAN.aktif;
  el.classList.toggle('gizli', !a);
  if (!a) return;
  const sn = Math.max(0, Math.round((Date.now() - new Date(a.baslangic)) / 1000));
  el.innerHTML = `<span class="donen"></span><span><b>Claude çalışıyor</b><br>${esc(a.ad)}${a.video ? ' · ' + esc(a.video) : ''}
    <br><span class="muted">${Math.floor(sn / 60)} dk ${sn % 60} sn${AJAN.sira.length ? ` · +${AJAN.sira.length} sırada` : ''}</span></span>`;
}
const ayniIs = (x, aid, video) => x && x.id.includes('-' + aid + '-') && (!video || x.video === video);
const calisiyorMu = (aid, video) => ayniIs(AJAN.aktif, aid, video);
const siradaMi = (aid, video) => AJAN.sira.some(x => ayniIs(x, aid, video));
function claudeDugme(id, etiket, aid, video) {
  const c = calisiyorMu(aid, video), s = siradaMi(aid, video);
  return `<button class="claude-btn" id="${id}" ${c || s || !AJAN.claude ? 'disabled' : ''}>${c ? '<span class="donen"></span> Çalışıyor…' : s ? '⏳ Sırada' : CLAUDE + ' ' + etiket}</button>`;
}

// ------------------------------------------------------------ SVG grafikler
function cizgiGrafik(noktalar, {w = 520, h = 190, ySon = null, renk = 'var(--vurgu)', xEtiket = ''} = {}) {
  if (!noktalar.length) return '<p class="bos">Veri yok</p>';
  const xs = noktalar.map(p => p[0]), ys = noktalar.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y1 = ySon ?? Math.max(...ys, 1);
  const P = 34, sx = x => P + (x - x0) / ((x1 - x0) || 1) * (w - P - 10), sy = y => h - 22 - y / y1 * (h - 34);
  let s = `<svg viewBox="0 0 ${w} ${h}" width="100%">`;
  for (let i = 0; i <= 4; i++) {
    const y = y1 * i / 4;
    s += `<line x1="${P}" x2="${w - 10}" y1="${sy(y)}" y2="${sy(y)}" style="stroke:var(--grid)"/><text x="2" y="${sy(y) + 4}">${Math.round(y)}</text>`;
  }
  s += `<text x="${w - 10}" y="${h - 4}" text-anchor="end">${esc(xEtiket)}</text>`;
  s += `<path d="${noktalar.map((p, i) => `${i ? 'L' : 'M'}${sx(p[0]).toFixed(1)},${sy(p[1]).toFixed(1)}`).join('')}" fill="none" style="stroke:${renk}" stroke-width="2.5" stroke-linejoin="round"/>`;
  if (noktalar.length < 25) noktalar.forEach(p => s += `<circle cx="${sx(p[0])}" cy="${sy(p[1])}" r="3.5" style="fill:${renk}"/>`);
  return s + '</svg>';
}
function cubukGrafik(etiketler, degerler, {w = 520, h = 190, renk = 'var(--vurgu)', son = null, ek = ''} = {}) {
  if (!degerler.some(v => v != null)) return '<p class="bos">Veri yok</p>';
  const m = son ?? Math.max(...degerler.map(v => v || 0), 1), bw = (w - 20) / degerler.length;
  let s = `<svg viewBox="0 0 ${w} ${h}" width="100%">`;
  degerler.forEach((v, i) => {
    const bh = (v || 0) / m * (h - 44), x = 10 + i * bw, gw = Math.min(bw - 12, 60);
    s += `<rect x="${x + (bw - gw) / 2}" y="${h - 22 - bh}" width="${gw}" height="${bh}" rx="6" style="fill:${renk}"/>` +
      `<text x="${x + bw / 2}" y="${h - 27 - bh}" text-anchor="middle" style="fill:var(--yazi);font-weight:600">${v ?? '—'}${v != null ? ek : ''}</text>` +
      `<text x="${x + bw / 2}" y="${h - 6}" text-anchor="middle">${esc(String(etiketler[i]).slice(0, 16))}</text>`;
  });
  return s + '</svg>';
}

// ------------------------------------------------------------ kanal seçimi
async function kanallariYukle() {
  const ks = await api('/api/kanallar');
  $('#kanalSec').innerHTML = ks.map(k => `<option value="${esc(k.id)}">${esc(k.ad)}</option>`).join('');
  if (!ks.length) { main.innerHTML = baslik('Kanal yok', 'Kanallar/ altında kanal klasörü bulunamadı.'); return false; }
  if (!K || !ks.some(k => k.id === K)) {
    if (ks.length === 1) { K = ks[0].id; localStorage.setItem('kanal', K); }
    else {
      main.innerHTML = baslik('Kanal seç') + `<div class="kart"><div class="liste">${ks.map(k =>
        `<a class="oge" href="#/ana" data-k="${esc(k.id)}"><div class="ad"><b>${esc(k.ad)}</b><span>Kanallar/${esc(k.id)}</span></div><span class="ok">›</span></a>`).join('')}</div></div>`;
      $$('[data-k]').forEach(a => a.onclick = () => { K = a.dataset.k; localStorage.setItem('kanal', K); });
      return false;
    }
  }
  $('#kanalSec').value = K;
  return true;
}
$('#kanalSec').onchange = e => { K = e.target.value; localStorage.setItem('kanal', K); location.hash = '#/ana'; yonlendir(); };

// ------------------------------------------------------------ Durum
async function pAna() {
  const d = await kapi('/ana');
  const bugun = new Date().toLocaleDateString('tr-TR', {weekday: 'long', day: 'numeric', month: 'long'});
  const akis = Object.entries(d.sayac).map(([k, n]) => `<div class="d-${k} ${n ? '' : 'sifir'}"><b>${n}</b><span>${DURUM_AD[k]}</span></div>`).join('');
  const hafta = d.hafta.map(g => `<div class="gun ${g.bugun ? 'bugun' : ''}"><b><span>${g.ad}</span><span>${+g.tarih.slice(8)}</span></b>
    ${g.videolar.map(v => `<div class="v d-${v.durum}">${esc(v.plan_saat || '')} ${esc(v.baslik || v.id)}</div>`).join('')}</div>`).join('');
  const todos = d.yapilacaklar.map(t => `<label class="kontrol"><input type="checkbox" data-t="${t.id}" ${t.yapildi ? 'checked' : ''}>
    <span style="${t.yapildi ? 'text-decoration:line-through' : ''}">${esc(t.metin)}</span></label>`).join('');
  const son = d.son_videolar.map(v => {
    const p = v.son_perf || {};
    return `<div class="oge"><div class="ad"><b>${esc(v.baslik || v.id)}</b><span>${tarihTR(v.yayin_tarihi)}</span></div>
      <span class="kucuk">${p.goruntulenme ?? '—'} izlenme · tutma ${p.ort_izlenme_yuzde != null ? '%' + p.ort_izlenme_yuzde : '—'}</span></div>`;
  }).join('');
  main.innerHTML = baslik('Kanal durumu', bugun[0].toUpperCase() + bugun.slice(1), '<a class="btn ana" href="#/yeni">+ Yeni video</a>') + `
  <div class="akis">${akis}</div>
  <div class="genis-dar">
    <div>
      <div class="kart"><h2>Bu hafta <a class="kucuk" href="#/takvim">Takvimi aç</a></h2><div class="hafta">${hafta}</div></div>
      <div class="kart"><h2>Son yayınlananlar</h2>${son ? `<div class="liste">${son}</div>` : '<p class="bos">Henüz yayınlanmış video yok</p>'}</div>
    </div>
    <div>
      <div class="kart claude"><h2><span>${CLAUDE} Claude notları</span>${claudeDugme('durumGuncelle', 'Güncelle', 'durum')}</h2>
        ${d.durum_md != null ? `<pre class="md">${esc(d.durum_md)}</pre>`
        : `<p class="muted kucuk" style="margin:0">Henüz not yok. <b>Güncelle</b>'ye bas; Claude kanalın durumunu, sıradaki adımları ve uyarıları yazsın.</p>`}</div>
      <div class="kart"><h2>Yapılacaklar</h2>${todos || '<p class="muted kucuk">Liste boş</p>'}
        <form id="todoForm" class="satir" style="margin-top:10px;flex-wrap:nowrap"><input type="text" id="yeniTodo" placeholder="Yeni görev ekle…"><button>Ekle</button></form></div>
    </div>
  </div>`;
  $$('[data-t]').forEach(c => c.onchange = () => dene(async () => { await kapi('/yapilacak/' + c.dataset.t, {json: {yapildi: c.checked}}); pAna(); }));
  $('#todoForm').onsubmit = e => { e.preventDefault(); dene(async () => { await kapi('/yapilacak', {json: {metin: $('#yeniTodo').value}}); pAna(); }); };
  $('#durumGuncelle').onclick = () => dene(async () => { await ajanCalistir('durum'); pAna(); });
}

// ------------------------------------------------------------ Videolar (liste)
async function pVideolar() {
  const d = await kapi('/videolar');
  const satir = v => {
    const hazirlik = Object.keys(d.ozgunluk).filter(k => v.ozgunluk[k]).length;
    const sag = v.puan_ort != null ? `<span class="puan">★ ${v.puan_ort}</span>` : '';
    return `<a class="oge" href="#/video/${enc(v.id)}"><span class="ikon d-${v.durum}">${esc(v.id.slice(0, 2))}</span><div class="ad"><b>${esc(v.baslik || v.id)}</b>
      <span>${esc(v.id)} · ${v.dosyalar.length ? 'video hazır' : 'video yok'} · özgünlük ${hazirlik}/${Object.keys(d.ozgunluk).length}${v.plan_tarih ? ' · ' + (v.durum === 'yayinlandi' ? 'yayınlandı ' : 'yayın ') + tarihTR(v.plan_tarih) + (v.plan_saat ? ' ' + v.plan_saat : '') : ''}</span></div>
      ${sag}${rozet(v.durum)}<span class="ok">›</span></a>`;
  };
  main.innerHTML = baslik('Videolar', 'Bir videoya tıkla: izle, puanla, yüklemeye hazırla.') +
    `<div class="kart">${d.videolar.length ? `<div class="liste">${d.videolar.map(satir).join('')}</div>` : '<p class="bos">videolar/ klasörü boş</p>'}</div>`;
}

// ------------------------------------------------------------ Video ayrıntı
async function pVideo(id) {
  const d = await kapi('/videolar');
  const v = d.videolar.find(x => x.id === id);
  if (!v) throw new Error('Video bulunamadı');
  let dosya = v.dosyalar[0];
  const maddeler = Object.entries(d.ozgunluk);
  const tamam = maddeler.filter(([k]) => v.ozgunluk[k]).length;
  const hepsi = tamam === maddeler.length;
  const yuklemede = ['yuklemeye_hazir', 'yuklendi'].includes(v.durum);
  let aksiyon;
  if (yuklemede) aksiyon = `<a class="btn ana" href="#/yukle/${enc(v.id)}">Yükleme ekranı →</a>`;
  else if (v.durum === 'yayinlandi') aksiyon = `<a class="btn" href="#/performans">Performansa git →</a>`;
  else aksiyon = `<button class="ana" id="hazir" ${hepsi && v.dosyalar.length ? '' : 'disabled'}>Yüklemeye hazır</button>`;

  main.innerHTML = baslik(esc(v.baslik || v.id), `videolar/${esc(v.id)}`, rozet(v.durum),
    '<a class="geri" href="#/videolar">‹ Videolar</a>') + `
  <div class="genis-dar">
    <div>
      <div class="kart">
        ${v.dosyalar.length > 1 ? `<select id="dosyaSec" style="margin-bottom:10px">${v.dosyalar.map(f => `<option>${esc(f)}</option>`).join('')}</select>` : ''}
        ${v.dosyalar.length ? `<div class="oynatici"><video id="oyn" controls preload="metadata"></video></div>`
          : '<p class="bos">Bu klasörde henüz mp4 yok.<br>Video üretilince burada görünecek.</p>'}
      </div>
      <div class="kart claude"><h2><span>${CLAUDE} Claude ile</span></h2>
        <div class="ajan-izgara">
          <div><b>Başlık, açıklama, etiketler</b><p>yt-package + yt-seo → yükleme formunu doldurur</p>${claudeDugme('aPaket', 'Üret', 'paket', v.id)}</div>
          <div><b>Kanca adayları</b><p>yt-script → 5 kanca, puanlı; Kanca testine gelir</p>${claudeDugme('aKanca', 'Üret', 'kanca', v.id)}</div>
          ${v.durum === 'yayinlandi' ? `<div><b>Performans analizi</b><p>nob-analiz → rapor + dersler</p>${claudeDugme('aAnaliz', 'Analiz et', 'analiz', v.id)}</div>`
            : `<div><b>Kayıt temizliği</b><p>yt-edit → ses kaydındaki boşluk/tekrar listesi</p><a class="btn" href="#/ajanlar/kurgu">Transkript gir →</a></div>`}
        </div>
      </div>
    </div>
    <div>
      ${v.dosyalar.length ? `<div class="kart"><h2>Puanla</h2>
        <div class="yildizlar">${[1, 2, 3, 4, 5].map(n => `<button data-y="${n}" title="${n} yıldız">★</button>`).join('')}</div>
        <p class="muted kucuk" style="margin:10px 0 0">Neyi etkiledi?</p>
        <div class="etiketler">${d.etiketler.map(e => `<button data-e="${e}">${ETIKET_AD[e]}</button>`).join('')}</div>
        <input type="text" id="pNot" placeholder="Not (isteğe bağlı)" style="margin-top:10px">
        <p style="margin:10px 0 0"><button id="puanKaydet">Kaydet</button></p>
        ${v.puanlar.length ? `<div class="gecmis" style="margin-top:12px">${v.puanlar.slice(0, 4).map(p =>
          `<div><span style="color:var(--yildiz)">${'★'.repeat(p.yildiz)}</span> ${esc((p.etiketler || '').split(',').filter(Boolean).map(e => ETIKET_AD[e]).join(', '))}
           ${p.notlar ? '· ' + esc(p.notlar) : ''} <span class="muted kucuk">${tarihTR(p.tarih)}</span></div>`).join('')}</div>` : ''}
      </div>` : ''}
      <div class="kart"><h2>Özgünlük kontrolü <span class="sayi">${tamam}/${maddeler.length}</span></h2>
        <div class="ilerleme"><i style="width:${tamam / maddeler.length * 100}%"></i></div>
        ${maddeler.map(([k, t]) => `<label class="kontrol"><input type="checkbox" data-oz="${k}" ${v.ozgunluk[k] ? 'checked' : ''}> <span>${esc(t)}</span></label>`).join('')}
        <div style="margin-top:14px">${aksiyon}</div>
        ${!yuklemede && v.durum !== 'yayinlandi' && !hepsi ? '<p class="muted kucuk" style="margin:8px 0 0">Tüm maddeler işaretlenince açılır.</p>' : ''}
      </div>
    </div>
  </div>`;

  const oyn = $('#oyn');
  const yukleVideo = () => { if (oyn) oyn.src = `/api/${enc(K)}/medya/${enc(v.id)}/${enc(dosya)}`; };
  yukleVideo();
  if ($('#dosyaSec')) $('#dosyaSec').onchange = e => { dosya = e.target.value; yukleVideo(); };

  let yildiz = 0;
  $$('[data-y]').forEach(b => b.onclick = () => {
    yildiz = +b.dataset.y;
    $$('[data-y]').forEach(x => x.classList.toggle('on', +x.dataset.y <= yildiz));
  });
  $$('[data-e]').forEach(b => b.onclick = () => b.classList.toggle('on'));
  if ($('#puanKaydet')) $('#puanKaydet').onclick = () => dene(async () => {
    if (!yildiz) throw new Error('Önce yıldız seç');
    await kapi(`/video/${enc(v.id)}/puan`, {json: {dosya, yildiz, notlar: $('#pNot').value,
      etiketler: $$('[data-e].on').map(b => b.dataset.e)}});
    toast('Puan kaydedildi'); pVideo(id);
  });
  $$('[data-oz]').forEach(c => c.onchange = () => dene(async () => {
    const body = {};
    $$('[data-oz]').forEach(x => body[x.dataset.oz] = x.checked);
    const r = await kapi(`/video/${enc(v.id)}/ozgunluk`, {json: body});
    if (r.uyari) toast(r.uyari, true);
    pVideo(id);
  }));
  if ($('#hazir')) $('#hazir').onclick = () => dene(async () => {
    await kapi(`/video/${enc(v.id)}/durum`, {json: {durum: 'yuklemeye_hazir'}});
    location.hash = '#/yukle/' + enc(v.id);
  });
  [['aPaket', 'paket'], ['aKanca', 'kanca'], ['aAnaliz', 'analiz']].forEach(([b, aid]) => {
    if ($('#' + b)) $('#' + b).onclick = () => dene(async () => { await ajanCalistir(aid, {video: v.id}); pVideo(id); });
  });
}

// ------------------------------------------------------------ Yeni video
async function pYeni() {
  const [rs, isler] = await Promise.all([kapi('/referanslar'), kapi('/isler')]);
  main.innerHTML = baslik('Yeni video', 'Konu yaz, görev dosyası oluşsun; senaryoyu Claude yazsın.', claudeDugme('fikirOner', 'Fikir öner', 'fikir')) + `
  <div class="genis-dar">
    <div class="kart">
      <label style="margin-top:0">Konu</label><input type="text" id="konu" placeholder="örn. Mikrodalga yemeği içeriden mi ısıtır?">
      <label>Referans video <span class="muted" style="font-weight:400">(isteğe bağlı, sadece yapısı kullanılır)</span></label>
      <select id="ref" style="width:100%"><option value="">Yok</option>${rs.map(r => `<option ${r.ozet ? '' : 'disabled'} value="${esc(r.dosya)}">${esc(r.dosya)}${r.ozet ? '' : ' (önce analiz et)'}</option>`).join('')}</select>
      <label>Not <span class="muted" style="font-weight:400">(isteğe bağlı)</span></label><textarea id="not" style="min-height:70px"></textarea>
      <p class="satir" style="margin:14px 0 0"><button class="ana" id="olustur">Görev oluştur</button>
        <button class="claude-btn" id="olusturYaz" ${!AJAN.claude ? 'disabled' : ''}>${CLAUDE} Oluştur ve senaryoyu yazdır</button></p>
    </div>
    <div class="kart adimlar"><h2>Nasıl ilerler?</h2>
      <p><i>1</i><span>Görev <code>isler/</code> klasörüne yazılır.</span></p>
      <p><i>2</i><span><b>Senaryo yazdır</b>'a bas: Claude olguları doğrular, 8 cümlelik senaryo, kaynaklar ve paket hazırlar.</span></p>
      <p style="margin:0"><i>3</i><span>Video klasörü <a href="#/videolar">Videolar</a>'da görünür; video motoruyla üretilir.</span></p>
    </div>
  </div>
  <div class="kart"><h2>Görevler <span class="sayi">${isler.length}</span></h2>${isler.length ? `<div class="liste">${isler.map(i =>
    `<div class="oge"><div class="ad"><b>${esc(i.konu)}</b><span>${esc(i.dosya)}${i.referans ? ' · ref: ' + esc(i.referans) : ''}${i.video_klasoru ? ' · → ' + esc(i.video_klasoru) : ''}</span></div>
     <span class="rozet r-${i.durum === 'bekliyor' ? 'yuklemeye_hazir' : 'yayinlandi'}">${esc(i.durum)}</span>
     ${i.durum === 'bekliyor' ? `<button class="claude-btn" data-yaz="${esc(i.dosya)}" ${!AJAN.claude ? 'disabled' : ''}>${CLAUDE} Senaryo yazdır</button>` : ''}</div>`).join('')}</div>`
    : '<p class="bos">Henüz görev yok</p>'}</div>`;
  const gorevIstemi = (dosya, i) => `Görev dosyası: Kanallar/${K}/isler/${dosya}\nKonu: ${i.konu}${i.notlar ? '\nNot: ' + i.notlar : ''}${i.referans ? '\nReferans stil özeti görev dosyasında; sadece yapı bilgisini kullan.' : ''}`;
  const olustur = () => kapi('/is', {json: {konu: $('#konu').value, referans: $('#ref').value, notlar: $('#not').value}});
  $('#olustur').onclick = () => dene(async () => { await olustur(); toast('Görev oluşturuldu'); pYeni(); });
  $('#olusturYaz').onclick = () => dene(async () => {
    const r = await olustur();
    await ajanCalistir('senaryo', {girdi: gorevIstemi(r.dosya, {konu: $('#konu').value, notlar: $('#not').value, referans: $('#ref').value})});
    pYeni();
  });
  $$('[data-yaz]').forEach(b => b.onclick = () => dene(async () => {
    const i = isler.find(x => x.dosya === b.dataset.yaz);
    await ajanCalistir('senaryo', {girdi: gorevIstemi(i.dosya, i)}); pYeni();
  }));
  $('#fikirOner').onclick = () => dene(async () => { await ajanCalistir('fikir'); location.hash = '#/ajanlar'; });
}

// ------------------------------------------------------------ Referanslar
async function pReferans() {
  const rs = await kapi('/referanslar');
  const kart = r => {
    const o = r.ozet;
    const bilgi = o ? `<table class="bilgi">
      <tr><th>Süre</th><td>${o.sure_sn} sn ${o.dikey ? '· dikey' : ''} · ses ${o.ses_var ? 'var' : 'yok'}</td></tr>
      <tr><th>Kesmeler</th><td>${o.kesme_sayisi} kesme · dakikada ${o.dakikada_kesme} · plan ort. ${o.ortalama_plan_suresi_sn} sn</td></tr>
      <tr><th>İlk 3 saniye</th><td>${o.ilk_3sn.kesme_sayisi} kesme${o.ilk_3sn.ilk_kesme_sn != null ? ' · ilk kesme ' + o.ilk_3sn.ilk_kesme_sn + ' sn' : ''}</td></tr>
      <tr><th>Yazı yoğunluğu</th><td>${o.yazi_yogunlugu_tahmini} <span class="muted kucuk">(yaklaşık)</span></td></tr></table>`
      : '<p class="muted kucuk">Henüz analiz edilmedi.</p>';
    return `<div class="kart"><h2>${esc(r.dosya)} <small>${r.boyut_mb} MB</small></h2>${bilgi}
      <p style="margin:12px 0 0"><button data-a="${esc(r.dosya)}" class="${o ? '' : 'ana'}">${o ? 'Yeniden analiz et' : 'Analiz et'}</button></p></div>`;
  };
  main.innerHTML = baslik('Referanslar', 'Örnek aldığın videoların sadece yapısını çıkarır.', '<button id="refAc">Klasörü aç</button>') + `
  <div class="not"><span>Videoları kanalın <code>referans/</code> klasörüne koy. Analiz süre, kesme sıklığı, ilk 3 saniye ve
    yaklaşık yazı yoğunluğunu kaydeder. Görüntü, ses veya metin saklanmaz ve kopyalanmaz.</span></div>
  ${rs.length ? `<div class="iki">${rs.map(kart).join('')}</div>` : '<div class="kart"><p class="bos">referans/ klasörü boş</p></div>'}`;
  $('#refAc').onclick = () => dene(() => kapi('/klasor-ac', {json: {yol: 'referans'}}));
  $$('[data-a]').forEach(b => b.onclick = () => dene(async () => {
    b.disabled = true; b.textContent = 'Analiz ediliyor…';
    await kapi(`/referans/${enc(b.dataset.a)}/analiz`, {method: 'POST'});
    toast('Analiz kaydedildi'); pReferans();
  }).finally(() => { b.disabled = false; }));
}

// ------------------------------------------------------------ Kanca testi
async function pKanca(arg) {
  const d = await kapi('/kanca');
  const secili = arg || sessionStorage.getItem('kancaVideo') || '';
  main.innerHTML = baslik('Kanca testi', 'Açılış seçeneklerini yan yana koy, en iyisini seç ve nedenini yaz.') + `
  <div class="kart">
    <div class="satir" style="flex-wrap:nowrap">
      <select id="kv" style="flex:1"><option value="">Video seç…</option>${d.videolar.map(v => `<option value="${esc(v.id)}" ${v.id === secili ? 'selected' : ''}>${esc(v.baslik || v.id)}</option>`).join('')}</select>
      <button id="senaryodan">Senaryodan / Claude'dan doldur</button>
      ${claudeDugme('kancaUret', 'Yeni adaylar ürettir', 'kanca')}
    </div>
    <p class="muted kucuk" style="margin:14px 0 8px">Seçenekleri yaz, sonra beğendiğin kutuya tıkla. Üçüncü seçenek isteğe bağlı.</p>
    <div class="secenekler" id="yeniSec">${[0, 1, 2].map(i => `<div class="secenek" data-i="${i}"><span class="harf">${'ABC'[i]}</span>
      <textarea id="s${i}" placeholder="İlk cümle…"></textarea></div>`).join('')}</div>
    <label>Neden bunu seçtin?</label><input type="text" id="neden">
    <p style="margin:14px 0 0"><button class="ana" id="kKaydet">Seçimi kaydet</button></p>
  </div>
  <div id="kancaAnaliz"></div>
  <div class="kart"><h2>Geçmiş testler <span class="sayi">${d.testler.length}</span></h2>${d.testler.length ? d.testler.map(t => `<div class="test">
    <p style="margin:0 0 8px"><b>${esc(t.video || t.konu || '—')}</b> <span class="muted kucuk">${tarihTR(t.tarih)}</span></p>
    <div class="secenekler">${t.secenekler.map((s, i) => `<div class="secenek ${i === t.secilen ? 'secili' : ''}"><span class="harf">${'ABC'[i]}</span>${i === t.secilen ? '<span>Seçildi</span>' : ''}<div>${esc(s)}</div></div>`).join('')}</div>
    ${t.neden ? `<p class="kucuk muted" style="margin:8px 0 0">Neden: ${esc(t.neden)}</p>` : ''}</div>`).join('') : '<p class="bos">Henüz test yok</p>'}</div>`;
  let sec = null;
  $$('#yeniSec .secenek').forEach(s => s.onclick = () => {
    sec = +s.dataset.i;
    $$('#yeniSec .secenek').forEach(x => x.classList.toggle('secili', x === s));
  });
  const analizGoster = async () => {
    const v = $('#kv').value, kutu = $('#kancaAnaliz');
    kutu.innerHTML = '';
    if (!v) return;
    let kj;
    for (const ad of ["kanca_analizi.json", "kancalar.json"]) {
      try { kj = JSON.parse((await kapi(`/dosya?yol=${enc(`videolar/${v}/${ad}`)}`)).icerik); if (kj.analiz || ad === "kancalar.json") break; } catch { kj = null; }
    }
    if (!kj) return;
    const an = kj.analiz || {}, ad = kj.adaylar || [];
    const TUR = {iyi: ['İyi', 'yesil'], sorun: ['Düzeltilmeli', 'turuncu'], risk: ['Risk', 'sari']};
    kutu.innerHTML = `<div class="kart claude"><h2><span>${CLAUDE} Claude'un kanca analizi</span><small>${esc(kj.kaynak || '')}</small></h2>
      ${an.ozet ? `<p style="margin:0 0 14px">${esc(an.ozet)}</p>` : ''}
      <table><thead><tr><th>Aday</th><th style="width:70px">Puan</th><th>Not</th></tr></thead><tbody>
      ${ad.map((a, i) => `<tr${i === kj.onerilen ? ' class="onerilen"' : ''}><td><b>${esc(a.metin)}</b>${i === kj.onerilen ? ' <span class="cip claude-cip">önerilen</span>' : ''}<br><span class="kucuk muted">${esc(a.formul || '')}</span></td>
        <td><span class="puan-rozet" style="--p:${Math.min(+a.puan || 0, 100)}">${esc(a.puan ?? '—')}</span></td><td class="kucuk muted">${esc(a.not || '')}</td></tr>`).join('')}</tbody></table>
      ${an.olcumler?.length ? `<div class="olcumler">${an.olcumler.map(o => `<div><span class="kucuk muted">${esc(o.ad)}</span><b>${esc(o.deger)}</b><span class="kucuk muted">${esc(o.hedef || '')}</span></div>`).join('')}</div>` : ''}
      ${an.bulgular?.length ? `<div class="bulgular">${an.bulgular.map(b => { const [et, renk] = TUR[b.tur] || [b.tur, 'sari'];
        return `<div class="bulgu ${renk}"><span class="rozet ${renk}">${esc(et)}</span><span>${esc(b.metin)}</span></div>`; }).join('')}</div>` : ''}
      ${an.oneri ? `<div class="not"><span><b>Öneri:</b> ${esc(an.oneri)}</span></div>` : ''}</div>`;
  };
  $('#kv').onchange = () => { sessionStorage.setItem('kancaVideo', $('#kv').value); analizGoster(); };
  analizGoster();
  const doldur = async () => {
    const v = $('#kv').value;
    if (!v) throw new Error('Önce video seç');
    const a = await kapi(`/video/${enc(v)}/kanca-adaylari`);
    if (!a.length) throw new Error('Bu video için aday yok; "Yeni adaylar ürettir"e bas');
    a.forEach((t, i) => $('#s' + i).value = t);
  };
  $('#senaryodan').onclick = () => dene(doldur);
  if (secili) dene(doldur);
  $('#kancaUret').onclick = () => dene(async () => {
    const v = $('#kv').value;
    if (!v) throw new Error('Önce video seç');
    await ajanCalistir('kanca', {video: v}); pKanca();
  });
  $('#kKaydet').onclick = () => dene(async () => {
    const s = [0, 1, 2].map(i => $('#s' + i).value.trim());
    if (sec === null || !s[sec]) throw new Error('Dolu bir seçeneğin kutusuna tıklayarak seç');
    const dolu = s.filter(Boolean);
    await kapi('/kanca', {json: {video: $('#kv').value || null, konu: $('#kv').value, secenekler: dolu,
      secilen: dolu.indexOf(s[sec]), neden: $('#neden').value}});
    toast('Kaydedildi'); pKanca();
  });
}

// ------------------------------------------------------------ Takvim / yayın planlayıcı
async function pTakvim() {
  const d = await kapi('/takvim');
  const ay = d.ayarlar, plan = d.claude_plan;
  const bekleyen = d.fikirler.filter(f => !/yayında/i.test(f.durum));
  const vidAd = Object.fromEntries(d.videolar.map(v => [v.id, v]));
  const iptaller = new Set(ay.plan_iptal || []);
  const anahtar = o => `${o.tarih}|${o.fikir}`;
  // Claude planındaki henüz videosu olmayan öneriler (iptal edilmemişler)
  const planFikir = (plan?.oneriler || []).filter(o => !o.video && o.fikir && o.tarih);
  // 4 haftalık ızgara
  const bugun = new Date(), bas = new Date(bugun);
  bas.setDate(bugun.getDate() - (bugun.getDay() + 6) % 7);
  const gunler = Array.from({length: 28}, (_, i) => { const g = new Date(bas); g.setDate(bas.getDate() + i); return g; });
  const x = (attr, val, ipucu) => `<button class="tx" ${attr}="${esc(val)}" title="${ipucu}">×</button>`;
  const izgara = gunler.map((g, i) => {
    const iso = isoGun(g), yayinGunu = ay.yayin_gunleri.includes((g.getDay() + 6) % 7);
    const vs = d.videolar.filter(v => v.plan_tarih === iso).map(v => `<div class="v d-${v.durum}">
        <a href="#/video/${enc(v.id)}">${v.plan_kilit ? '<span title="Tarihi sen verdin; otomatik plan dokunmaz">📌</span> ' : ''}${esc(v.plan_saat || '')} ${esc(v.baslik || v.id)}</a>
        ${v.durum !== 'yayinlandi' ? x('data-vi', v.id, 'Takvimden çıkar') : ''}</div>`);
    const el = d.el_eklenen.filter(e => e.tarih === iso).map(e => `<div class="v el"><span>📌 ${esc(e.saat || '')} ${esc(e.baslik)}</span>${x('data-el', e.id, 'Kaldır')}</div>`);
    const pf = planFikir.filter(o => o.tarih === iso && !iptaller.has(anahtar(o))).map(o => `<div class="v oneri" title="Claude önerisi, video henüz yok">
        <span>${esc(o.saat || '')} ${esc(o.fikir)}</span>${x('data-pi', anahtar(o), 'Bu öneriyi iptal et')}</div>`);
    return `<div class="tgun ${iso === isoGun(bugun) ? 'bugun' : ''} ${yayinGunu ? 'yayin' : ''} ${g < new Date(isoGun(bugun)) ? 'gecmis' : ''}">
      <b>${g.getDate()}${i === 0 || g.getDate() === 1 ? ' ' + g.toLocaleDateString('tr-TR', {month: 'short'}) : ''}
        <button class="tarti" data-gunsec="${iso}" title="Bu güne ekle">+</button></b>${vs.join('')}${el.join('')}${pf.join('')}</div>`;
  }).join('');
  const iptalListe = planFikir.filter(o => iptaller.has(anahtar(o)));
  // Claude planı: kapanır kartlar
  const uyg = ay.plan_uygulandi;
  const uygulandi = uyg && plan && uyg.plan === plan.olusturma;
  const GUNLER_UZUN = ['Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz'];
  const ao = plan?.ayar_onerisi;
  const bolum = (ad, ic, acik = false) => ic ? `<details class="alt" ${acik ? 'open' : ''}><summary>${ad}</summary><div>${ic}</div></details>` : '';
  const planKart = plan && plan.oneriler?.length ? `<details class="kart claude acilir"><summary><span>${CLAUDE} <b>Claude'un planı</b></span>
      <small>${tarihTR(plan.olusturma)} · ${plan.oneriler.length} öneri ${uygulandi ? '· <b style="color:var(--yesil)">takvime işlendi</b>' : ''}</small></summary>
    ${plan.durum_ozeti ? `<p style="margin:12px 0">${esc(plan.durum_ozeti)}</p>` : ''}
    ${bolum(`Taktikler (${plan.taktik?.length || 0})`, plan.taktik?.length ? `<div class="taktikler">${plan.taktik.map(x => `<div class="taktik"><b>${esc(x.degisiklik)}</b>
        <span>${esc(x.neden || '')}</span>${x.veri ? `<span class="cip">${esc(x.veri)}</span>` : ''}</div>`).join('')}</div>` : '')}
    ${bolum(`Seriler (${plan.seri_durumu?.length || 0})`, plan.seri_durumu?.length ? `<div class="olcumler">${plan.seri_durumu.map(s => `<div><span class="kucuk muted">${esc(s.seri)}</span>
        <b>bu hafta ${esc(s.bu_hafta_gun ?? '—')} gün</b><span class="kucuk muted">${s.yayinlanan ? `${s.yayinlanan} yayında · medyan ${esc(s.medyan_goruntulenme ?? '—')}` : 'veri yok'} — ${esc(s.neden || '')}</span></div>`).join('')}</div>` : '')}
    ${bolum(`Önerilen sıra (${plan.oneriler.length})`, `
    ${ao && (ao.yayin_gunleri || ao.yayin_saati) ? `<div class="not"><span><b>Yayın düzeni önerisi:</b> ${(ao.yayin_gunleri || []).map(g => GUNLER_UZUN[g]).join(', ')} ${esc(ao.yayin_saati || '')} — ${esc(ao.neden || '')}</span></div>` : ''}
    <table><thead><tr><th style="width:30px"><input type="checkbox" id="pTum" checked></th><th>Gün</th><th>Video</th><th>Seri</th><th>Format</th><th>Neden</th></tr></thead><tbody>
    ${plan.oneriler.map(o => `<tr class="${!o.video && iptaller.has(anahtar(o)) ? 'iptal' : ''}"><td>${o.video ? `<input type="checkbox" data-pv="${esc(o.video)}" checked>` : ''}</td>
      <td style="white-space:nowrap"><b>${['Paz', 'Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt'][new Date(o.tarih + 'T12:00').getDay()]}</b> ${tarihTR(o.tarih)} ${esc(o.saat || '')}</td>
      <td><b>${esc(o.video ? (vidAd[o.video]?.baslik || o.video) : o.fikir)}</b><br><span class="kucuk muted">${esc(o.hazirlik || (o.video ? '' : 'henüz üretilmedi'))}${o.video && vidAd[o.video]?.plan_kilit ? ' · 📌 tarihini sen verdin, değişmez' : ''}</span></td>
      <td class="kucuk">${esc(o.seri || '—')}</td>
      <td><span class="cip">${o.format === 'uzun' ? 'Uzun' : 'Short'}</span></td>
      <td class="kucuk muted">${esc(o.neden || '')}</td></tr>`).join('')}</tbody></table>
    ${plan.not ? `<p class="kucuk muted">${esc(plan.not)}</p>` : ''}
    <p class="satir" style="margin:12px 0 0"><button class="${uygulandi ? '' : 'ana'}" id="planUygula">${uygulandi ? 'Yeniden işle' : 'Seçilenleri takvime işle'}</button>
      ${ao ? '<label class="kontrol" style="margin:0"><input type="checkbox" id="ayarDa" checked> <span>yayın düzeni önerisini de uygula</span></label>' : ''}</p>`)}
    </details>` : '';
  const secenek = [...d.videolar.filter(v => v.durum !== 'yayinlandi').map(v => `<option value="v:${esc(v.id)}">🎬 ${esc(v.baslik || v.id)}</option>`),
    ...bekleyen.map(f => `<option value="f:${esc(f.fikir)}">💡 ${esc(f.no)} · ${esc(f.fikir)}</option>`)].join('');
  main.innerHTML = baslik('Takvim', 'Yayın günlerini belirle, videoları yerleştir. 📌 = senin kararın, otomatik plan dokunmaz.',
    `<button id="ytEsitle" title="Resmi YouTube API ile (salt okuma) planlı/yayında durumunu ve saatini alır">↻ YouTube'dan eşitle</button><button id="dagit">Boş günlere dağıt</button>${claudeDugme('claudePlan', 'Claude ile planla', 'plan')}`) + `
  <div class="kart"><h2>Önümüzdeki 4 hafta <small>günün yanındaki + ile ekle, × ile çıkar</small></h2>
    <div class="takvim-bas">${GUN_AD.map(g => `<span>${g}</span>`).join('')}</div><div class="takvim">${izgara}</div>
    <form id="ekleForm" class="satir ekle-form"><b>Takvime ekle</b>
      <select id="ekSec"><option value="">— video veya fikir seç —</option>${secenek}<option value="yaz">✏️ Başka (kendim yazayım)</option></select>
      <input type="text" id="ekYaz" placeholder="Başlık / not" style="display:none">
      <input type="date" id="ekTarih" required><input type="time" id="ekSaat" value="${esc(ay.yayin_saati)}"><button class="ana">Ekle</button></form>
    ${iptalListe.length ? `<p class="kucuk muted" style="margin:10px 0 0">İptal ettiğin öneriler: ${iptalListe.map(o => `<span class="cip">${tarihTR(o.tarih)} · ${esc(o.fikir)} <button class="tx" data-geri="${esc(anahtar(o))}" title="Geri getir">↺</button></span>`).join(' ')}</p>` : ''}</div>
  ${planKart}
  <details class="kart acilir"><summary><b>Yayın düzeni</b><small>${ay.yayin_gunleri.map(g => GUN_AD[g]).join(', ')} · ${esc(ay.yayin_saati)} · otomatik planlama ${ay.oto_plan !== false ? 'açık' : 'kapalı'}</small></summary>
    <label class="anahtar" style="margin-top:12px"><input type="checkbox" id="otoPlan" ${ay.oto_plan !== false ? 'checked' : ''}><span class="kaydirici"></span>
      <span><b>Otomatik planlama</b><br><span class="muted kucuk">Yeni performans verisi girilince Claude önce videoyu analiz eder, sonra planı yeniler ve takvime işler; veri yoksa haftada bir yeniler. 📌 işaretli (senin verdiğin) tarihlere dokunmaz, iptal ettiklerini tekrar önermez. Hiçbir şey yayınlanmaz.</span></span></label>
    <div class="satir" style="margin-top:14px"><div class="gun-sec">${GUN_AD.map((g, i) => `<button data-gun="${i}" class="${ay.yayin_gunleri.includes(i) ? 'on' : ''}">${g}</button>`).join('')}</div>
      <input type="time" id="ySaat" value="${esc(ay.yayin_saati)}"><button id="ayKaydet">Kaydet</button></div></details>
  <details class="kart acilir"><summary><b>Videolar</b><small>${d.videolar.length} video · tarih/saat değişikliği anında kaydedilir</small></summary><table style="margin-top:10px"><thead><tr><th>Video</th><th>Durum</th><th style="width:160px">Gün</th><th style="width:120px">Saat</th><th>Plan</th></tr></thead><tbody>
    ${d.videolar.map(v => `<tr><td><b>${esc(v.baslik || v.id)}</b></td><td>${rozet(v.durum)}</td>
      <td><input type="date" data-v="${esc(v.id)}" data-a="plan_tarih" value="${esc(v.plan_tarih || '')}"></td>
      <td><input type="time" data-v="${esc(v.id)}" data-a="plan_saat" value="${esc(v.plan_saat || '')}"></td>
      <td class="kucuk">${v.durum === 'yayinlandi' ? '—' : v.plan_kilit ? `📌 senin kararın <button class="kucuk" data-serbest="${esc(v.id)}">Otomatiğe bırak</button>` : 'otomatik'}</td></tr>`).join('')}</tbody></table></details>
  <details class="kart acilir"><summary><b>Sıradaki fikirler</b><small>${bekleyen.length} fikir · fikirler/havuz.md</small></summary><div class="liste" style="margin-top:10px">
    ${bekleyen.map(f => `<div class="oge"><span class="ikon">${esc(f.no)}</span><div class="ad"><b>${esc(f.fikir)}</b><span>${esc(f.aci)}</span></div>
      <span class="rozet ${/kayıt|yap/i.test(f.durum) ? 'r-senaryo' : 'r-fikir'}" title="${esc(f.durum)}">${esc(f.durum.split(/[\s(→—]/)[0] || '—')}</span></div>`).join('')}</div></details>`;
  $$('[data-gun]').forEach(b => b.onclick = () => b.classList.toggle('on'));
  $('#otoPlan').onchange = e => dene(async () => {
    await kapi('/ayarlar', {json: {oto_plan: e.target.checked}});
    toast(e.target.checked ? 'Otomatik planlama açık' : 'Otomatik planlama kapalı');
  });
  $('#ayKaydet').onclick = () => dene(async () => {
    await kapi('/ayarlar', {json: {yayin_gunleri: $$('[data-gun].on').map(b => +b.dataset.gun), yayin_saati: $('#ySaat').value}});
    toast('Yayın düzeni kaydedildi'); pTakvim();
  });
  $('#ytEsitle').onclick = () => dene(async () => {
    const r = await kapi('/youtube/esitle', {method: 'POST'});
    toast(r.videolar.length ? r.videolar.map(v => `${v.video}: ${v.gorunurluk === 'public' ? 'yayında' : v.planli ? 'planlandı ' + v.yayin : v.gorunurluk}`).join(' · ') : 'Linki girilmiş video yok');
    pTakvim();
  });
  $('#dagit').onclick = () => dene(async () => {
    const r = await kapi('/takvim/dagit', {method: 'POST'});
    toast(r.atanan.length ? `${r.atanan.length} video yerleştirildi` : 'Tarihsiz video yok'); pTakvim();
  });
  $('#claudePlan').onclick = () => dene(async () => { await ajanCalistir('plan'); pTakvim(); });
  if ($('#planUygula')) {
    $('#pTum').onchange = e => $$('[data-pv]').forEach(c => c.checked = e.target.checked);
    $('#planUygula').onclick = () => dene(async () => {
      const r = await kapi('/takvim/claude-uygula', {json: {videolar: $$('[data-pv]:checked').map(c => c.dataset.pv), ayar: !!$('#ayarDa')?.checked}});
      toast(`${r.uygulanan} video takvime işlendi${r.ayar_degisti ? ', yayın düzeni güncellendi' : ''}`); pTakvim();
    });
  }
  // elle düzenleme
  $('#ekSec').onchange = e => { $('#ekYaz').style.display = e.target.value === 'yaz' ? '' : 'none'; };
  $$('[data-gunsec]').forEach(b => b.onclick = () => { $('#ekTarih').value = b.dataset.gunsec; $('#ekSec').focus(); $('#ekleForm').scrollIntoView({block: 'center', behavior: 'smooth'}); });
  $('#ekleForm').onsubmit = e => { e.preventDefault(); dene(async () => {
    const s = $('#ekSec').value, tarih = $('#ekTarih').value, saat = $('#ekSaat').value;
    if (!s) throw new Error('Video veya fikir seç');
    if (s.startsWith('v:')) await kapi(`/video/${enc(s.slice(2))}`, {json: {plan_tarih: tarih, plan_saat: saat}});
    else await kapi('/takvim/ekle', {json: {tarih, saat, baslik: s === 'yaz' ? $('#ekYaz').value : s.slice(2)}});
    toast('Takvime eklendi 📌'); pTakvim();
  }); };
  $$('[data-vi]').forEach(b => b.onclick = () => dene(async () => {
    await kapi(`/video/${enc(b.dataset.vi)}`, {json: {plan_tarih: '', plan_saat: ''}}); toast('Takvimden çıkarıldı; otomatik plan geri koymaz'); pTakvim();
  }));
  $$('[data-el]').forEach(b => b.onclick = () => dene(async () => { await kapi(`/takvim/el/${b.dataset.el}/kaldir`, {method: 'POST'}); toast('Kaldırıldı'); pTakvim(); }));
  $$('[data-pi]').forEach(b => b.onclick = () => dene(async () => { await kapi('/takvim/iptal', {json: {anahtar: b.dataset.pi}}); toast('Öneri iptal edildi'); pTakvim(); }));
  $$('[data-geri]').forEach(b => b.onclick = () => dene(async () => { await kapi('/takvim/iptal', {json: {anahtar: b.dataset.geri, iptal: false}}); toast('Geri getirildi'); pTakvim(); }));
  $$('[data-serbest]').forEach(b => b.onclick = () => dene(async () => { await kapi(`/video/${enc(b.dataset.serbest)}`, {json: {kilit: false}}); toast('Artık otomatik plan yönetir'); pTakvim(); }));
  $$('input[data-v]').forEach(i => i.onchange = () => dene(async () => {
    await kapi(`/video/${enc(i.dataset.v)}`, {json: {[i.dataset.a]: i.value}}); toast('Kaydedildi 📌'); pTakvim();
  }));
}

// ------------------------------------------------------------ Performans
async function pPerformans() {
  const vids = await kapi('/performans');
  const ad = vids.map(v => v.baslik || v.id), son = v => v.olcumler.at(-1) || {};
  const kart = v => {
    const p = son(v), t = v.tutma[0];
    const gor = v.olcumler.filter(o => o.goruntulenme != null).map((o, i) => [i, o.goruntulenme]);
    return `<div class="kart"><h2><span>${esc(v.baslik || v.id)}</span>
        <span class="satir"><small>${tarihTR(v.yayin_tarihi)}${v.url ? ` · <a href="${esc(v.url)}" target="_blank" rel="noopener">YouTube'da aç</a>` : ''}</small>
        <button data-ekle="${esc(v.id)}">Veri ekle</button>${claudeDugme('an-' + v.id, 'Analiz et', 'analiz', v.id).replace('id="', 'data-an="' + esc(v.id) + '" id="')}</span></h2>
      <div class="akis" style="grid-template-columns:repeat(4,1fr)">
        <div><b>${p.goruntulenme ?? '—'}</b><span>Görüntüleme</span></div>
        <div><b>${p.ort_izlenme_yuzde != null ? '%' + p.ort_izlenme_yuzde : '—'}</b><span>Ort. izlenme</span></div>
        <div><b>${p.izleyen_yuzde != null ? '%' + Math.round(100 - p.izleyen_yuzde) : '—'}</b><span>Kaydırma oranı</span></div>
        <div><b>${p.abone ?? '—'}</b><span>Abone</span></div></div>
      <div class="iki" style="margin:0"><div><p class="grafik-bas">Tutma eğrisi</p>${t ? cizgiGrafik(t.noktalar, {ySon: 100, xEtiket: 'videodaki konum'}) : '<p class="bos">Tutma CSV\'si yüklenmedi</p>'}</div>
        <div><p class="grafik-bas">Görüntüleme (ölçüm sırasıyla)</p>${gor.length > 1 ? cizgiGrafik(gor, {renk: 'var(--turuncu)', xEtiket: 'ölçüm'}) : '<p class="bos">Grafik için en az 2 ölçüm gerekli</p>'}</div></div>
      </div>`;
  };
  main.innerHTML = baslik('Performans', 'Yayınlanmış videolar. Kaydırma oranı = 100 − izlemeyi seçenler %.',
    '<button id="ozetUret">Özet üret → ogrenilenler.md</button>') +
    (vids.length ? `<div class="iki"><div class="kart"><h2>Görüntüleme</h2>${cubukGrafik(ad, vids.map(v => son(v).goruntulenme ?? null))}</div>
      <div class="kart"><h2>Kaydırma oranı</h2>${cubukGrafik(ad, vids.map(v => son(v).izleyen_yuzde != null ? Math.round(100 - son(v).izleyen_yuzde) : null), {renk: 'var(--turuncu)', son: 100, ek: '%'})}</div></div>
      ${vids.map(kart).join('')}`
    : '<div class="kart"><p class="bos">Henüz yayınlanmış video yok.<br>Yükleme ekranında "Yüklendi" ile işaretlenen videolar burada görünür.</p></div>');
  $('#ozetUret').onclick = () => dene(async () => {
    const r = await kapi('/ozet', {method: 'POST'}); toast(`ogrenilenler.md güncellendi (${r.video_sayisi} video)`);
  });
  $$('[data-ekle]').forEach(b => b.onclick = () => veriEkle(b.dataset.ekle));
  $$('[data-an]').forEach(b => b.onclick = () => dene(async () => { await ajanCalistir('analiz', {video: b.dataset.an}); pPerformans(); }));
}

function veriEkle(v) {
  const alanlar = [['goruntulenme', 'Görüntüleme'], ['ort_izlenme_yuzde', 'Ort. izlenme %'], ['izleyen_yuzde', 'İzlemeyi seçen %'],
    ['ort_izlenme_sn', 'Ort. süre (sn)'], ['begeni', 'Beğeni'], ['abone', 'Abone']];
  modal(`<h2>Veri ekle</h2>
    <div class="sekme"><button class="secili" data-sk="csv">Studio CSV</button><button data-sk="elle">Elle gir</button></div>
    <form id="fCsv"><label>Dosya türü</label><select name="tur" style="width:100%"><option value="ozet">Özet tablo (Tablo verileri.csv)</option><option value="tutma">Tutma eğrisi</option></select>
      <label>CSV dosyası</label><input type="file" name="dosya" accept=".csv,text/csv">
      <p class="satir" style="margin:18px 0 0"><button class="ana">Yükle</button><button type="button" class="kapat">Vazgeç</button></p></form>
    <form id="fElle" style="display:none"><div class="iki" style="margin:0;gap:0 12px">
      <div><label>Tarih</label><input type="date" name="tarih" style="width:100%"></div>
      ${alanlar.map(([n, l]) => `<div><label>${l}</label><input type="text" name="${n}"></div>`).join('')}</div>
      <p class="satir" style="margin:18px 0 0"><button class="ana">Kaydet</button><button type="button" class="kapat">Vazgeç</button></p></form>`);
  $$('[data-sk]').forEach(b => b.onclick = () => {
    $$('[data-sk]').forEach(x => x.classList.toggle('secili', x === b));
    $('#fCsv').style.display = b.dataset.sk === 'csv' ? '' : 'none';
    $('#fElle').style.display = b.dataset.sk === 'elle' ? '' : 'none';
  });
  $$('#modal .kapat').forEach(b => b.onclick = modalKapat);
  $('#fCsv').onsubmit = e => { e.preventDefault(); dene(async () => {
    const fd = new FormData($('#fCsv')); fd.append('video', v);
    if (!$('#fCsv [name=dosya]').files.length) throw new Error('CSV dosyası seç');
    await kapi('/performans/csv', {method: 'POST', body: fd}); modalKapat(); toast('CSV işlendi'); pPerformans();
  }); };
  $('#fElle').onsubmit = e => { e.preventDefault(); dene(async () => {
    const body = Object.fromEntries(new FormData($('#fElle'))); body.video = v;
    await kapi('/performans', {json: body}); modalKapat(); toast('Kaydedildi'); pPerformans();
  }); };
}

// ------------------------------------------------------------ Yükleme ekranı
async function pYukle(v) {
  const d = await kapi('/video/' + enc(v));
  const geri = `<a class="geri" href="#/video/${enc(v)}">‹ ${esc(d.baslik || d.id)}</a>`;
  if (!['yuklemeye_hazir', 'yuklendi'].includes(d.durum)) {
    main.innerHTML = baslik('Yükleme', '', '', geri) + `<div class="kart"><p class="bos">Yükleme ekranı, video "Yüklemeye hazır" olunca açılır.<br>Şu an: ${rozet(d.durum)}</p></div>`;
    return;
  }
  const pk = d.paket;
  const pkDeger = {baslik: pk?.baslik, aciklama: pk?.aciklama, etiketler: (pk?.etiketler || []).join(', '), oynatma_listesi: pk?.oynatma_listesi};
  const doldurulan = [];
  const deger = a => { if (d[a]) return d[a]; if (pkDeger[a]) { doldurulan.push(a); return pkDeger[a]; } return ''; };
  const yol = d.tam_yollar[0] || '(mp4 yok)';
  const alan = (id, ad, a, {cok = false, sinir = 0} = {}) => {
    const val = deger(a);
    return `<div class="alan-bas"><label for="${id}">${ad}${doldurulan.includes(a) ? ' <span class="cip claude-cip">✦ Claude</span>' : ''}</label>
      <span>${sinir ? `<span class="sayac" id="${id}Say"></span>` : ''}<button class="kopyala" data-kop="${id}">Kopyala</button></span></div>
    ${cok ? `<textarea id="${id}" style="min-height:170px">${esc(val)}</textarea>` : `<input type="text" id="${id}" value="${esc(val)}">`}`;
  };
  const alanlarHTML = alan('fBaslik', 'Başlık', 'baslik', {sinir: 100}) + alan('fAciklama', 'Açıklama', 'aciklama', {cok: true, sinir: 5000}) +
    alan('fEtiket', 'Etiketler', 'etiketler', {sinir: 500}) + alan('fListe', 'Oynatma listesi', 'oynatma_listesi');
  const claudeKart = `<div class="kart claude"><h2><span>${CLAUDE} Claude paketi</span>${pk ? '<span class="sayi">hazır</span>' : ''}</h2>
    ${pk ? `<p class="kucuk muted" style="margin:0 0 6px">Başlık seçenekleri (tıkla → forma gelir):</p>
      <div class="cipler">${[pk.baslik, ...(pk.baslik_alternatifleri || [])].filter(Boolean).map(b => `<button class="cip-btn" data-bas="${esc(b)}">${esc(b)}</button>`).join('')}</div>
      ${pk.kapak_yazisi ? `<p class="kucuk" style="margin:10px 0 0"><span class="muted">Kapak yazısı:</span> <b>${esc(pk.kapak_yazisi)}</b></p>` : ''}
      ${pk.hedef_sorgular?.length ? `<p class="kucuk" style="margin:4px 0 0"><span class="muted">Hedef aramalar:</span> ${pk.hedef_sorgular.map(esc).join(' · ')}</p>` : ''}`
      : '<p class="muted kucuk" style="margin:0">Henüz paket yok. Claude başlık, açıklama, etiket ve oynatma listesi önersin.</p>'}
    <p class="satir" style="margin:12px 0 0">${claudeDugme('paketUret', pk ? 'Yeniden üret' : 'Claude ile doldur', 'paket', v)}${pk ? '<button id="paketAktar">Tümünü forma aktar</button>' : ''}</p></div>`;
  main.innerHTML = baslik('Yükle', esc(d.baslik || d.id), rozet(d.durum), geri) + `
  <div class="genis-dar">
    <div class="kart">
      <div class="mod"><button class="secili">Manuel yükle</button>
        <button id="mOto" ${d.api.hazir ? '' : 'disabled'} title="${esc(d.api.neden || '')}">Otomatik (API)</button></div>
      ${d.api.hazir ? '' : '<p class="muted kucuk" style="margin:-10px 0 12px">Otomatik yükleme kurulu değil, kurulum README.md\'de.</p>'}
      ${doldurulan.length ? '<div class="not"><span>✦ işaretli alanlar Claude\'un paketinden dolduruldu. Kontrol et, sonra <b>Değişiklikleri kaydet</b>.</span></div>' : ''}
      <p class="muted kucuk" style="margin:0">Studio formundaki sırayla: kopyala → yapıştır.</p>
      ${alanlarHTML}
      <div class="alan-bas"><label>Yayın tarihi / saati</label><button class="kopyala" data-kop="fZaman">Kopyala</button></div>
      <div class="satir"><input type="date" id="fTarih" value="${esc(d.plan_tarih || '')}"><input type="time" id="fSaat" value="${esc(d.plan_saat || '')}">
        ${d.plan_tarih ? '' : '<a class="kucuk" href="#/takvim">Takvimden planla</a>'}</div>
      <input type="hidden" id="fZaman">
      <p style="margin:18px 0 0"><button class="ana" id="kaydet">Değişiklikleri kaydet</button></p>
    </div>
    <div class="yapiskan">
      ${claudeKart}
      <div class="kart"><h2>Dosya</h2>
        <div class="yol"><code id="yol">${esc(yol)}</code><button class="kopyala" data-kop="yol">Kopyala</button></div>
        <button id="klasor">Klasörü aç</button></div>
      <div class="kart"><h2>Adımlar</h2>${d.adimlar.map(a => `<label class="kontrol"><input type="checkbox"> <span>${esc(a)}</span></label>`).join('')}</div>
      <div class="kart"><h2>Yüklendi mi?</h2>
        <p class="muted kucuk" style="margin:0 0 8px">Video linkini yapıştır. Durum "Yayınlandı" olur, performans takibi başlar.</p>
        <input type="url" id="link" placeholder="https://youtube.com/shorts/…">
        <p style="margin:10px 0 0"><button class="ana" id="yuklendi">Yüklendi olarak işaretle</button></p>
        ${d.video_id ? `<p class="kucuk" style="margin:10px 0 0">Video ID <code>${esc(d.video_id)}</code> · <a href="https://studio.youtube.com/video/${esc(d.video_id)}/edit" target="_blank" rel="noopener">Studio'da aç</a></p>` : ''}
      </div>
    </div>
  </div>`;
  const sayaclar = () => [['fBaslik', 100], ['fAciklama', 5000], ['fEtiket', 500]].forEach(([id, sinir]) => {
    const e = $('#' + id), s = $('#' + id + 'Say');
    const f = () => { s.textContent = `${e.value.length} / ${sinir}`; s.classList.toggle('asim', e.value.length > sinir); };
    e.oninput = f; f();
  });
  sayaclar();
  const zaman = () => $('#fZaman').value = [$('#fTarih').value, $('#fSaat').value].filter(Boolean).join(' ');
  $('#fTarih').onchange = $('#fSaat').onchange = zaman; zaman();
  $$('[data-kop]').forEach(b => b.onclick = () => dene(async () => {
    const el = $('#' + b.dataset.kop);
    await navigator.clipboard.writeText(el.value ?? el.textContent);
    b.textContent = 'Kopyalandı ✓'; b.classList.add('tamam');
    setTimeout(() => { b.textContent = 'Kopyala'; b.classList.remove('tamam'); }, 1000);
  }));
  $$('[data-bas]').forEach(b => b.onclick = () => { $('#fBaslik').value = b.dataset.bas; sayaclar(); toast('Başlık forma geldi; kaydetmeyi unutma'); });
  if ($('#paketAktar')) $('#paketAktar').onclick = () => {
    $('#fBaslik').value = pkDeger.baslik || ''; $('#fAciklama').value = pkDeger.aciklama || '';
    $('#fEtiket').value = pkDeger.etiketler || ''; $('#fListe').value = pkDeger.oynatma_listesi || '';
    sayaclar(); toast('Paket forma aktarıldı; kontrol edip kaydet');
  };
  $('#paketUret').onclick = () => dene(async () => { await ajanCalistir('paket', {video: v}); pYukle(v); });
  const kaydet = () => kapi('/video/' + enc(v), {json: {baslik: $('#fBaslik').value, aciklama: $('#fAciklama').value,
    etiketler: $('#fEtiket').value, oynatma_listesi: $('#fListe').value, plan_tarih: $('#fTarih').value, plan_saat: $('#fSaat').value}});
  $('#kaydet').onclick = () => dene(async () => { await kaydet(); toast('Kaydedildi'); pYukle(v); });
  $('#klasor').onclick = () => dene(() => kapi('/klasor-ac', {json: {yol: 'videolar/' + v + '/' + (d.dosyalar[0] || '')}}));
  $('#yuklendi').onclick = () => dene(async () => {
    await kapi(`/video/${enc(v)}/yuklendi`, {json: {url: $('#link').value}});
    toast('Yayınlandı olarak işaretlendi'); location.hash = '#/performans';
  });
  $('#mOto').onclick = () => dene(async () => {
    await kaydet();
    modal(`<h2>YouTube'a gizli olarak yüklensin mi?</h2>
      <div class="not sari"><span>Tek video yüklenecek. Görünürlük <b>Gizli</b>, çocuklara yönelik <b>değil</b>. Yayına almak sana kalır.</span></div>
      <table><tr><th>Dosya</th><td class="kucuk">${esc(yol)}</td></tr><tr><th>Başlık</th><td>${esc($('#fBaslik').value)}</td></tr>
      <tr><th>Açıklama</th><td><pre class="md" style="max-height:160px">${esc($('#fAciklama').value)}</pre></td></tr><tr><th>Etiketler</th><td>${esc($('#fEtiket').value)}</td></tr></table>
      <p class="satir" style="margin:16px 0 0"><button class="ana" id="onayla">Onaylıyorum, yükle</button><button id="vazgec">Vazgeç</button></p><div id="ilerleme"></div>`);
    $('#vazgec').onclick = modalKapat;
    $('#onayla').onclick = () => dene(async () => {
      $('#onayla').disabled = $('#vazgec').disabled = true;
      $('#ilerleme').innerHTML = '<p class="muted">Yükleniyor… İlk seferde tarayıcıda Google izin ekranı açılır.</p>';
      try {
        const r = await kapi(`/video/${enc(v)}/api-yukle`, {json: {onay: true, dosya: d.dosyalar[0]}});
        $('#ilerleme').innerHTML = `<p>✓ Gizli olarak yüklendi. <a href="${esc(r.studio)}" target="_blank" rel="noopener">Studio'da aç</a></p><p><button id="kapat">Kapat</button></p>`;
        $('#kapat').onclick = () => { modalKapat(); pYukle(v); };
      } finally { $('#vazgec').disabled = false; }
    });
  });
}

// ------------------------------------------------------------ Ajanlar sayfası
async function pAjanlar(odak) {
  const [L, isler, vd] = await Promise.all([api('/api/ajanlar'), kapi('/ajan-isler'), kapi('/videolar')]);
  AJAN.claude = L.claude; AJAN.aktif = L.aktif; AJAN.sira = L.sira || [];
  const vidSec = (aid, zorunlu) => `<select data-vs="${aid}"><option value="">${zorunlu ? 'Video seç…' : 'Video (isteğe bağlı)'}</option>
    ${vd.videolar.map(v => `<option value="${esc(v.id)}">${esc(v.baslik || v.id)}</option>`).join('')}</select>`;
  const kart = a => `<div class="kart ajan ${odak === a.id ? 'odak' : ''}" id="ajan-${a.id}">
    <h2><span>${esc(a.ad)}</span></h2>
    <p class="muted kucuk aciklama">${esc(a.aciklama)}</p>
    <div class="cipler">${a.beceriler.map(b => `<span class="cip">/${esc(b)}</span>`).join('') || '<span class="cip">Claude</span>'}</div>
    <div class="ajan-form">
      ${a.video ? vidSec(a.id, a.video === 'gerekli') : ''}
      ${a.girdi ? `<textarea data-gs="${a.id}" placeholder="${esc(a.girdi[0])}" style="min-height:${a.girdi[1] ? 100 : 48}px"></textarea>` : ''}
    </div>
    <button class="claude-btn genis" data-calis="${a.id}" ${!L.claude ? 'disabled' : ''}>${calisiyorMu(a.id) ? '<span class="donen"></span> Çalışıyor… (yine de sıraya ekle)' : siradaMi(a.id) ? '⏳ Sırada · bir tane daha ekle' : CLAUDE + ' Çalıştır'}</button></div>`;
  const gruplar = ['Yayın', 'Üretim', 'Analiz', 'Genel', 'Uzun video'];
  const sure = j => { const s = Math.round(((j.bitis ? new Date(j.bitis) : new Date()) - new Date(j.baslangic)) / 1000); return `${Math.floor(s / 60)} dk ${s % 60} sn`; };
  const isSatir = j => `<a class="oge" href="#" data-is="${esc(j.id)}"><span class="ikon d-${j.durum === 'bitti' ? 'yayinlandi' : j.durum === 'hata' ? 'hata' : j.durum === 'sirada' ? 'fikir' : 'yuklemeye_hazir'}">${j.durum === 'bitti' ? '✓' : j.durum === 'hata' ? '!' : j.durum === 'sirada' ? '⏳' : '<span class="donen"></span>'}</span>
    <div class="ad"><b>${esc(j.ad)}${j.video ? ' · ' + esc(j.video) : ''}</b><span>${j.durum === 'sirada' ? 'sırada bekliyor' : `${tarihTR(j.baslangic)} ${j.baslangic.slice(11, 16)} · ${sure(j)}`}${j.maliyet_usd != null ? ' · $' + j.maliyet_usd.toFixed(2) : ''}${j.cikti ? ' · ' + esc(j.cikti) : ''}</span></div>
    <span class="ok">›</span></a>`;
  main.innerHTML = baslik('Claude ajanları', 'Skill\'leri panelden çalıştır. Sonuçlar dosyaya yazılır; hiçbir şey yayınlanmaz.') +
    (L.claude ? '' : '<div class="not sari"><span><b>claude</b> komutu bulunamadı. Claude Code kurulu olmalı.</span></div>') + `
    <div class="kart"><h2>Son çalışmalar <span class="sayi">${isler.length}</span></h2>${isler.length ? `<div class="liste">${isler.slice(0, 8).map(isSatir).join('')}</div>` : '<p class="bos">Henüz çalışma yok</p>'}</div>
    ${gruplar.map(g => {
      const ag = L.ajanlar.filter(a => a.grup === g);
      return ag.length ? `<h3 class="bolum">${g}</h3><div class="ajanlar">${ag.map(kart).join('')}</div>` : '';
    }).join('')}`;
  if (odak && $('#ajan-' + odak)) $('#ajan-' + odak).scrollIntoView({block: 'center'});
  $$('[data-calis]').forEach(b => b.onclick = () => dene(async () => {
    const aid = b.dataset.calis;
    await ajanCalistir(aid, {video: $(`[data-vs="${aid}"]`)?.value || null, girdi: $(`[data-gs="${aid}"]`)?.value || ''});
    pAjanlar();
  }));
  $$('[data-is]').forEach(a => a.onclick = e => { e.preventDefault(); isGoster(isler.find(j => j.id === a.dataset.is)); });
}

function isGoster(j) {
  modal(`<h2>${esc(j.ad)}${j.video ? ' · ' + esc(j.video) : ''}</h2>
    <p class="kucuk muted" style="margin:-6px 0 12px">${esc(j.baslangic.replace('T', ' '))} · ${esc(j.durum)}${j.maliyet_usd != null ? ' · $' + j.maliyet_usd.toFixed(2) : ''}</p>
    ${j.uyari ? `<div class="not sari"><span>${esc(j.uyari)}</span></div>` : ''}
    <pre class="md sonuc">${esc(j.sonuc || (j.durum === 'calisiyor' ? 'Çalışıyor…' : '(boş)'))}</pre>
    <p class="satir" style="margin:16px 0 0">${j.cikti ? `<button id="dosyaGoster">Dosyayı göster</button>` : ''}<button class="kapat">Kapat</button></p>`);
  $$('#modal .kapat').forEach(b => b.onclick = modalKapat);
  if ($('#dosyaGoster')) $('#dosyaGoster').onclick = () => dene(async () => {
    const r = await kapi('/dosya?yol=' + enc(j.cikti));
    $('#modal .sonuc').textContent = r.icerik;
    $('#dosyaGoster').remove();
  });
}

// ------------------------------------------------------------ yönlendirme
const SAYFALAR = {ana: pAna, videolar: pVideolar, yeni: pYeni, referans: pReferans, kanca: pKanca, takvim: pTakvim,
  performans: pPerformans, video: pVideo, yukle: pYukle, ajanlar: pAjanlar, uretilen: pVideolar};
const MENU = {video: 'videolar', yukle: 'videolar', uretilen: 'videolar'};
async function yonlendir(yerinde) {
  if (!(await dene(kanallariYukle))) return;
  let [, sayfa = 'ana', arg] = location.hash.split('/');
  if (!SAYFALAR[sayfa]) sayfa = 'ana';
  $$('nav a').forEach(a => a.classList.toggle('aktif', a.dataset.s === (MENU[sayfa] || sayfa)));
  if (!yerinde) { main.innerHTML = '<p class="muted">Yükleniyor…</p>'; window.scrollTo(0, 0); }
  const y = window.scrollY;
  await dene(() => SAYFALAR[sayfa](arg ? decodeURIComponent(arg) : undefined));
  if (yerinde) window.scrollTo(0, y);
}
window.onhashchange = () => yonlendir();
$('#modal').onclick = e => { if (e.target.id === 'modal' && !$('#onayla')?.disabled) modalKapat(); };
setInterval(() => { if (AJAN.aktif) ajanGostergesi(); }, 1000);
(async () => {
  const L = await api('/api/ajanlar').catch(() => ({claude: false, aktif: null}));
  AJAN.claude = L.claude; AJAN.aktif = L.aktif; AJAN.sira = L.sira || [];
  if (L.aktif) { ajanGostergesi(); ajanIzle(); }
  yonlendir();
})();
