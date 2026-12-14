// Runs in the isolated world. Return only a state, never document data.
function officialControl(activate) {
  if (!/^https:\/\/(?:www\.)?scribd\.com\/(?:document|doc|presentation)\/\d+(?:[/?#]|$)/.test(location.href)) return 'unsupported';
  const control = [...document.querySelectorAll('button')].find(button =>
    /^download(?: pdf)?$/i.test((button.getAttribute('aria-label') || button.innerText).trim()) &&
    button.checkVisibility({checkOpacity:true, checkVisibilityCSS:true}) &&
    !button.closest('[disabled],[inert],[aria-disabled="true"],[aria-hidden="true"]'));
  if (!control) return 'missing';
  if (!activate) return 'available';
  control.click();
  return 'opened';
}
const statusLine = document.querySelector('#status');
const action = document.querySelector('#download');
const messages = {
  unsupported:'Unsupported tab. Open a Scribd document to check its options.',
  missing:'No enabled Download button detected. Check the site menu or contact the publisher. Restricted exports are unsupported.',
  available:'Download button found. Scribd will confirm eligibility and formats.',
  opened:'Continue on Scribd. If blocked or cancelled, no file is saved by this extension.',
  error:'Unable to check this tab. Reopen the extension or use the site directly.'
};
async function check(activate) {
  action.hidden = true;
  let state;
  try {
    const [tab] = await chrome.tabs.query({active:true,currentWindow:true});
    if (!/^https:\/\/(?:www\.)?scribd\.com\//.test(tab.url || '')) state = 'unsupported';
    else {
      const [frame] = await chrome.scripting.executeScript({
        target:{tabId:tab.id}, func:officialControl, args:[activate]
      });
      state = frame.result;
    }
  } catch { state = 'error'; }
  statusLine.textContent = messages[state] || messages.error;
  action.hidden = state !== 'available';
}
action.onclick = () => check(true);
check(false);
