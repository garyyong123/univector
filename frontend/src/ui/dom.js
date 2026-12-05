// DOM helpers. User and server text is ALWAYS inserted with textContent / text nodes,
// never with innerHTML, so a campus name like "<img onerror=...>" stays plain text.

// el('div', {class: 'x', dataset: {id: 1}, onclick: fn}, ['text', otherNode])
export function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key === 'dataset') Object.assign(node.dataset, value);
    else if (key.startsWith('on') && typeof value === 'function') node.addEventListener(key.slice(2), value);
    else if (value === true) node.setAttribute(key, '');
    else node.setAttribute(key, String(value));
  }
  for (const child of [].concat(children)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

// Font Awesome icon: icon('route') -> <i class="fa-solid fa-route" aria-hidden="true">
export function icon(name, extra = '') {
  return el('i', { class: `fa-solid fa-${name} ${extra}`.trim(), 'aria-hidden': 'true' });
}

export function clear(node) {
  node.replaceChildren();
  return node;
}

export function $(selector, root = document) {
  return root.querySelector(selector);
}
