const slides = document.querySelectorAll('.slide');
document.querySelectorAll('.dots button').forEach((b, i) =>
  b.onclick = () => slides.forEach((s, j) => s.classList.toggle('active', i === j)));

const timer = document.getElementById('timer');
function tick() {
  const end = new Date(); end.setHours(24, 0, 0, 0);
  const s = Math.floor((end - Date.now()) / 1000);
  timer.textContent = [s / 3600, s / 60 % 60, s % 60].map(n => String(Math.floor(n)).padStart(2, '0')).join(':');
}
tick(); setInterval(tick, 1000);

const total = document.getElementById('total');
if (total) {
  const bank = document.getElementById('bank'), line = document.getElementById('fee-line');
  const update = () => {
    const isBank = document.querySelector('[name=payment]:checked').value === 'Bank';
    total.textContent = Number(total.dataset.base) + (isBank ? 0 : Number(total.dataset.fee));
    if (line) line.hidden = isBank;
    if (bank) { bank.hidden = !isBank; bank.querySelector('input').required = isBank; }
  };
  document.querySelectorAll('[name=payment]').forEach(r => r.onchange = update);
  update();
}
