// ── Til (Language) ────────────────────────────────────────────────────────────
function setLang(lang) {
  localStorage.setItem('lang', lang);
  document.querySelectorAll('[data-uz],[data-ru]').forEach(el => {
    const text = el.dataset[lang];
    if (text) el.textContent = text;
  });
  document.querySelectorAll('.lang-btn').forEach(btn => btn.classList.remove('active'));
  document.querySelector(`.lang-btn[onclick="setLang('${lang}')"]`).classList.add('active');
}

// Sahifa ochilganda til qo'llanadi
document.addEventListener('DOMContentLoaded', () => {
  const lang = localStorage.getItem('lang') || 'uz';
  setLang(lang);
});

// ── Mobile menu ───────────────────────────────────────────────────────────────
function toggleMenu() {
  document.getElementById('mobileMenu').classList.toggle('open');
}

// ── Modal ─────────────────────────────────────────────────────────────────────
function openModal(pid, name) {
  document.getElementById('modalProductId').value = pid;
  document.getElementById('modalProductName').textContent = name;
  document.getElementById('modalOverlay').classList.add('open');
  document.getElementById('zakazModal').classList.add('open');
  document.getElementById('zakazIsm').focus();
}

function closeModal() {
  document.getElementById('modalOverlay').classList.remove('open');
  document.getElementById('zakazModal').classList.remove('open');
}

// ESC bilan yopish
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

// ── Buyurtma yuborish ─────────────────────────────────────────────────────────
async function submitZakaz(e) {
  e.preventDefault();
  const lang = localStorage.getItem('lang') || 'uz';
  const pid  = document.getElementById('modalProductId').value;
  const name = document.getElementById('modalProductName').textContent;
  const ism  = document.getElementById('zakazIsm').value;
  const tel  = document.getElementById('zakazTel').value;
  const izoh = document.getElementById('zakazIzoh').value;

  try {
    const resp = await fetch('/zakaz', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pid, name, ism, tel, izoh }),
    });
    if (resp.ok) {
      closeModal();
      showToast(lang === 'uz' ? '✅ Buyurtma qabul qilindi! Tez orada qo\'ng\'iroq qilamiz.' : '✅ Заказ принят! Скоро позвоним.');
      e.target.reset();
    } else {
      showToast(lang === 'uz' ? '❌ Xatolik yuz berdi. Qayta urinib ko\'ring.' : '❌ Ошибка. Попробуйте снова.');
    }
  } catch {
    showToast(lang === 'uz' ? '❌ Internet xatosi.' : '❌ Ошибка сети.');
  }
}

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 4000);
}
