const input = document.querySelector('input');
const button = document.querySelector('button');
const preview = document.querySelector('pre');
const message = document.querySelector('[role=status]');
input.onchange = async () => {
  button.disabled = true;
  preview.textContent = '';
  const file = input.files[0];
  if (!file || !/\.txt$/i.test(file.name) || !file.size || file.size > 1048576) {
    message.textContent = 'Choose a nonempty .txt file up to 1 MiB.';
    return;
  }
  try {
    const text = new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
    if (file !== input.files[0]) return;
    preview.textContent = text;
    message.textContent = 'Preview ready.';
    button.disabled = false;
  } catch { message.textContent = 'Cannot read this file as UTF-8.'; }
};
button.onclick = () => window.print();
