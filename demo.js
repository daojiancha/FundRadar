const items = document.querySelector('#items');
const original = items.firstElementChild;
const second = original.cloneNode(true);
second.querySelector('.trace b').textContent = '000011';
second.querySelector('.trace strong').textContent = '8.00%';

function forecast(correction) {
  const card = second.cloneNode(true);
  card.querySelector('.meta span').textContent = correction ? '预告更正' : '业绩预告';
  card.querySelector('.meta').lastChild.textContent = correction ? '10-20　07:20' : '10-19　09:00';
  card.querySelector('h2').textContent = correction ? '甲公司业绩预告更正公告' : '甲公司业绩预告';
  card.querySelector('.trace b:last-of-type').textContent = '甲公司';
  card.querySelector('.trace strong').textContent = '4.00%';
  card.querySelector('aside b').textContent = correction ? '仅标题' : '正文摘录';
  card.querySelector('aside').lastChild.textContent = correction
    ? '　请对照原预告，核对更正项目、原因和适用期间。'
    : '　“预计净利润为100万元至120万元。”已有更正公告，优先核对更正原文。';
  return card;
}
const samples = {'000022':[original], '000011':[forecast(true),second,forecast(false)]};
for (const button of document.querySelectorAll('[data-fund]')) {
  button.onclick = () => {
    const selected = samples[button.dataset.fund];
    items.replaceChildren(...selected);
    document.querySelector('#count').textContent = selected.length + ' 条关联公告';
    for (const option of document.querySelectorAll('[data-fund]'))
      option.setAttribute('aria-pressed', String(option === button));
  };
}

for (const button of document.querySelectorAll('[data-copy]')) {
  const label = button.textContent;
  let timer;
  button.onclick = async () => {
    const target = document.getElementById(button.dataset.copy);
    try {
      await navigator.clipboard.writeText(target.textContent);
      button.textContent = '已复制 ✓';
    } catch {
      const range = new Range();
      range.selectNodeContents(target);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      button.textContent = '请手动复制';
    }
    clearTimeout(timer);
    timer = setTimeout(() => { button.textContent = label; }, 2400);
  };
}
