// Bullets are plain text. This state belongs only to the open editing session.
export function setupBulletList(input, button, changed) {
  let composing = false;
  let pointerSelection = null;
  let before = null;
  const prefix = text => text.startsWith('• ') ? 2 : text.startsWith('•') ? 1 : 0;
  const line = () => {
    const caret = input.selectionStart;
    const start = caret ? input.value.lastIndexOf('\n', caret - 1) + 1 : 0;
    const next = input.value.indexOf('\n', caret);
    const end = next < 0 ? input.value.length : next;
    return { start, end, text: input.value.slice(start, end) };
  };
  const active = () => prefix(line().text) === 2 || line().text === '•';
  const reflect = () => button.setAttribute('aria-pressed', String(active()));
  // Remember previously written items so deleting/retyping their first letter
  // can deliberately override capitalization. Keep offsets across text edits.
  let capitalText = input.value, insertingCapital = false;
  let begun = new Set();
  let offset = 0;
  for (const text of input.value.split('\n')) {
    if (text.startsWith('• ') && text.slice(2).trim()) begun.add(offset);
    offset += text.length + 1;
  }
  const rememberCapital = () => {
    const next = input.value;
    if (next !== capitalText) {
      let start = 0, end = capitalText.length, tail = next.length;
      while (start < end && start < tail && capitalText[start] === next[start]) start++;
      while (end > start && tail > start && capitalText[end - 1] === next[tail - 1]) { end--; tail--; }
      const shifted = new Set();
      for (const pos of begun) {
        const moved = pos < start ? pos : pos >= end ? pos + tail - end : -1;
        if (moved >= 0 && (!moved || next[moved - 1] === '\n') && next.slice(moved, moved + 2) === '• ') shifted.add(moved);
      }
      begun = shifted; capitalText = next;
    }
    const current = line();
    if (current.text.startsWith('• ') && current.text.slice(2).trim()) begun.add(current.start);
  };
  input.addEventListener('beforeinput', event => {
    rememberCapital();
    const current = line(), doc = input.ownerDocument;
    if (insertingCapital || composing || input.composing || event.isComposing || !event.cancelable ||
        event.inputType !== 'insertText' || !event.data || [...event.data].length !== 1 || !/\p{Ll}/u.test(event.data) ||
        input.selectionStart !== input.selectionEnd || input.selectionStart !== current.start + 2 ||
        current.text !== '• ' || begun.has(current.start)) return;
    const upper = event.data.toLocaleUpperCase('tr-TR');
    if (upper === event.data || typeof doc?.execCommand !== 'function') return;
    // Native plain-text insertion keeps browser Undo/Redo. If unsupported,
    // leave the event untouched and retain the keyboard's autocapitalize hint.
    const old = input.value;
    insertingCapital = true;
    try { doc.execCommand('insertText', false, upper); }
    catch { /* Native keyboard input remains available if insertion is denied. */ }
    finally { insertingCapital = false; }
    if (input.value !== old) { event.preventDefault(); rememberCapital(); changed(); }
  });
  input.addEventListener('input', rememberCapital);
  const replace = (start, end, text, from = start + text.length, to = from) => {
    const scroll = input.scrollTop, height = input.scrollHeight;
    input.setRangeText(text, start, end, 'preserve');
    input.setSelectionRange(from, to);
    changed();
    // A cancelled native Return will not reveal its caret for us. Keep the
    // new item visible inside the capped textarea without scrolling the page.
    input.scrollTop = to === input.value.length ? input.scrollHeight : scroll + (text.includes('\n') ? input.scrollHeight - height : 0);
    reflect();
  };
  const removeEmpty = current => {
    // Leave both surrounding newlines intact; exiting a list is not a join.
    replace(current.start, current.end, '', current.start);
  };
  const edit = type => {
    if (!active() || composing || input.composing) return false;
    const current = line();
    const count = prefix(current.text);
    const from = input.selectionStart, to = input.selectionEnd;
    const empty = count && !current.text.slice(count).trim();
    if (type === 'insertLineBreak' || type === 'insertParagraph') {
      if (empty && from === to) { removeEmpty(current); }
      else if (count && from === to && from < current.start + count) replace(current.start + count, current.start + count, '\n• ');
      else replace(from, to, '\n• ');
      return true;
    }
    if (count && from === to && (
      (type === 'deleteContentBackward' && from > current.start && (empty || from <= current.start + count)) ||
      (type === 'deleteContentForward' && from === current.start)
    )) {
      if (empty) removeEmpty(current);
      else replace(current.start, current.start + count, '', from - Math.min(count, from - current.start));
      return true;
    }
    return false;
  };

  button.setAttribute('aria-pressed', 'false');
  button.addEventListener('pointerdown', event => {
    if (event.button !== 0 || event.isPrimary === false) return;
    pointerSelection = [input.selectionStart, input.selectionEnd];
    // Keep the textarea focused (and the mobile keyboard open) on a pointer tap.
    event.preventDefault();
  });
  button.addEventListener('pointercancel', () => { pointerSelection = null; });
  button.addEventListener('keydown', () => { pointerSelection = null; });
  button.addEventListener('click', () => {
    const selection = pointerSelection;
    pointerSelection = null;
    input.focus({ preventScroll: true });
    if (selection) input.setSelectionRange(...selection);
    if (composing || input.composing) return;
    const current = line();
    const count = prefix(current.text);
    const from = input.selectionStart, to = input.selectionEnd;
    if (active()) {
      if (count && !current.text.slice(count).trim()) removeEmpty(current);
      else if (count) replace(current.start, current.start + count, '', Math.max(current.start, from - count), Math.max(current.start, to - count));
    } else {
      if (!count) replace(current.start, current.start, '• ', from + 2, to + 2);
      else if (count === 1) replace(current.start + 1, current.start + 1, ' ', Math.max(current.start + 2, from + 1), Math.max(current.start + 2, to + 1));
    }
    reflect();
  });
  // beforeinput covers physical keyboards and soft keyboards that emit no
  // useful keydown. Use just one Enter path, so one Return cannot add two items.
  input.addEventListener('beforeinput', event => {
    before = { ...line(), value: input.value, from: input.selectionStart, to: input.selectionEnd, type: event.inputType };
    if (!event.isComposing && event.cancelable && edit(event.inputType)) {
      event.preventDefault();
      before = null;
    }
  });
  if (!('onbeforeinput' in input)) input.addEventListener('keydown', event => {
    if (!event.isComposing && event.keyCode !== 229 && edit({ Enter: 'insertLineBreak', Backspace: 'deleteContentBackward', Delete: 'deleteContentForward' }[event.key])) event.preventDefault();
  });
  input.addEventListener('input', event => {
    const previous = before;
    before = null;
    // Some soft keyboards cannot cancel beforeinput. Repair only their exact
    // empty-item edit, never a selection, paste, history edit or composition.
    if (!composing && !input.composing && !event.isComposing && previous && previous.from === previous.to && /^•\s*$/.test(previous.text)) {
      if (['insertLineBreak', 'insertParagraph'].includes(previous.type) &&
          input.value === previous.value.slice(0, previous.from) + '\n' + previous.value.slice(previous.to)) {
        replace(previous.start, previous.end + 1, '', previous.start);
      } else if ((previous.type === 'deleteContentBackward' && previous.from > previous.start ||
                  previous.type === 'deleteContentForward' && previous.from === previous.start)) {
        const current = line();
        if (current.start === previous.start && /^[•\s]*$/.test(current.text) &&
            input.value === previous.value.slice(0, previous.start) + current.text + previous.value.slice(previous.end)) removeEmpty(current);
      }
    }
    reflect();
  });
  input.addEventListener('compositionstart', () => { composing = true; });
  input.addEventListener('compositionend', () => { composing = false; before = null; reflect(); });
  for (const event of ['select', 'keyup', 'click']) input.addEventListener(event, reflect);
  reflect();
  return reflect;
}
