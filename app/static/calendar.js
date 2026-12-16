/* Optional calendar category. Main dashboard logic does not depend on this file. */
(() => {
  const el = id => document.getElementById(id);
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const text = value => escape(globalThis.addressPrivacy.screen(value));
  const stamp = value => value == null ? 'None' : new Date(value*1000).toLocaleString();
  let data = null;
  let busy = false;
  async function api(path = '', options) {
    const response = await fetch('/api/calendar'+path, {...options, signal:AbortSignal.timeout(15000)});
    const value = await response.json();
    if (response.status === 401) { location.replace('/login'); throw new Error('Reconnect this browser'); }
    if (!response.ok) throw new Error(typeof value.detail === 'string' ? value.detail : 'Check the task title, date, time zone and group.');
    return value;
  }
  function resetForm() {
    el('calendar-id').value = '';
    el('calendar-title').value = '';
    el('calendar-note').value = '';
    el('calendar-repeat').value = 'once';
    el('calendar-action').value = 'report';
    document.querySelectorAll('#calendar-providers input').forEach(input => { input.checked = false; });
    el('calendar-enabled').checked = true;
    el('calendar-timezone').value = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
    const next = new Date(Date.now()+5*60000);
    next.setMinutes(next.getMinutes()-next.getTimezoneOffset());
    el('calendar-start').value = next.toISOString().slice(0,16);
    el('calendar-save').textContent = 'Save task';
  }
  function providerChoices() {
    if (!data) return;
    const group = el('calendar-group').value;
    el('calendar-providers').querySelectorAll('input').forEach(input => {
      const d = data.destinations.find(d => d.provider === input.value);
      const unavailable = !d || !d.enabled || (d.groups.length > 0 && !d.groups.includes(group));
      input.disabled = unavailable && !input.checked;
      input.parentElement.querySelector('span').textContent = unavailable ? ' (enable for this group in notification settings)' : '';
    });
  }
  function render() {
    if (!data) return;
    const selected = el('calendar-group').value;
    const options = data.groups.map(g => `<option value="${escape(g.id)}">${text(g.name)}</option>`).join('');
    if (el('calendar-group').innerHTML !== options) {
      el('calendar-group').innerHTML = options;
      if (data.groups.some(g => g.id === selected)) el('calendar-group').value = selected;
    }
    if (!el('calendar-providers').children.length) {
      el('calendar-providers').innerHTML = ['discord','slack','telegram','twilio'].map(p => `<label class="check-label"><input type="checkbox" value="${p}">${p === 'twilio' ? 'Twilio SMS' : p[0].toUpperCase()+p.slice(1)}<span class="detail"></span></label>`).join('');
    }
    providerChoices();
    const open = new Set([...document.querySelectorAll('#calendar-tasks details[open]')].map(e => e.dataset.task));
    el('calendar-tasks').innerHTML = data.tasks.map(t => `<article class="notice"><h4>${text(t.title)}</h4><p class="detail">${text(t.group_name)} · ${t.action === 'report' ? 'Month-to-date report' : 'Reminder'} · ${escape(t.repeat)} · ${t.providers.length ? t.providers.map(escape).join(', ') : 'Local only'} · ${text(t.timezone)}</p><p>${t.enabled ? 'Active' : 'Paused / finished'}${t.stop_after_next ? ' · Finishes after its next run' : ''} · Next: ${escape(stamp(t.next_run))}</p><div class="calendar-commands"><button type="button" data-calendar-action="edit" data-id="${escape(t.id)}">Edit</button>${t.next_run != null ? `<button type="button" data-calendar-action="${t.enabled ? 'pause' : 'resume'}" data-id="${escape(t.id)}">${t.enabled ? 'Pause' : 'Resume'}</button>` : ''}${t.enabled && t.next_run != null ? `<a href="/api/calendar/${encodeURIComponent(t.id)}/reminders.ics" download>Optional calendar reminder file</a>` : ''}</div><details class="calendar-remove" data-task="${escape(t.id)}" ${open.has(t.id) ? 'open' : ''}><summary>Remove task…</summary><p class="detail">Keep it as it is by closing this menu, finish the next occurrence first, or cancel future work. Saved results are kept.</p>${t.next_run != null ? `<button type="button" data-calendar-action="after_next" data-id="${escape(t.id)}">Finish next run, then remove</button>` : ''}<button type="button" data-calendar-action="cancel" data-id="${escape(t.id)}">Cancel future runs and remove</button></details></article>`).join('') || '<p class="empty">No scheduled tasks. Add a reminder or report above.</p>';
    const box = el('calendar-history');
    const old = box.querySelector('.calendar-history-scroll');
    const scroll = old ? old.scrollTop : 0;
    const expanded = new Set([...box.querySelectorAll('details[open]')].map(e => e.dataset.run));
    box.innerHTML = '<div class="calendar-history-scroll">'+data.history.map(r => `<article class="notice"><strong>${text(r.title)}</strong><p class="detail">${text(r.group_name)} · Due ${escape(stamp(r.scheduled_for))} · Completed ${escape(stamp(r.ran_at))} · ${escape(r.state)}</p><p>${text(r.message)}</p>${r.deliveries.length ? r.deliveries.map(d => `<p class="detail">${escape(d.provider)}: ${escape(d.state)} · ${text(d.detail)}</p>`).join('') : '<p class="detail">Saved locally; no notification destination selected.</p>'}${r.report ? `<details data-run="${escape(r.id)}" ${expanded.has(String(r.id)) ? 'open' : ''}><summary>Saved report</summary><p>${escape(r.report.month)} (UTC) · Available ${escape(r.report.available_days.toFixed(2))} days · ${escape(r.report.device_incidents)} device incident(s) · ${escape(r.report.delays.count)} delayed checks</p><p class="detail">Fully reachable ${(r.report.seconds.green/3600).toFixed(2)}h · Partial ${(r.report.seconds.yellow/3600).toFixed(2)}h · Unreachable ${(r.report.seconds.red/3600).toFixed(2)}h · Unknown ${(r.report.seconds.unknown/3600).toFixed(2)}h</p>${r.report.delays.devices.map(d => `<p class="detail">${text(d.name)}: ${escape(d.count)} delayed checks · Worst ${escape(d.worst_ms)} ms</p>`).join('')}</details>` : ''}</article>`).join('')+'</div>';
    box.querySelector('.calendar-history-scroll').scrollTop = scroll;
    if (!data.history.length) box.innerHTML = '<p class="empty">No completed tasks yet.</p>';
    el('calendar-unavailable').textContent = data.error || '';
    el('calendar-unavailable').hidden = !data.error;
  }
  async function refresh() {
    if (busy) return;
    try {
      const first = !data;
      data = await api();
      if (first) el('calendar-editor').open = !data.tasks.length;
      el('calendar-controls').hidden = false;
      render();
    } catch (error) {
      if (!data) el('calendar-controls').hidden = true;
      el('calendar-unavailable').textContent = error.message;
      el('calendar-unavailable').hidden = false;
    }
  }
  async function mount() {
    const response = await fetch('/static/calendar.html');
    if (!response.ok) return;
    el('calendar-events').innerHTML = await response.text();
    resetForm();
    el('calendar-group').addEventListener('change',providerChoices);
    el('calendar-clear').addEventListener('click',resetForm);
    el('calendar-form').addEventListener('submit', async event => {
      event.preventDefault();
      const id = el('calendar-id').value;
      const payload = {title:el('calendar-title').value.trim(), group_id:el('calendar-group').value,
        action:el('calendar-action').value, start_local:el('calendar-start').value,
        timezone:el('calendar-timezone').value.trim(), repeat:el('calendar-repeat').value,
        providers:[...el('calendar-providers').querySelectorAll('input:checked')].map(input => input.value),
        note:el('calendar-note').value.trim(), enabled:el('calendar-enabled').checked};
      busy = true; el('calendar-save').disabled = true;
      try {
        await api(id ? '/'+encodeURIComponent(id) : '', {method:id ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
        resetForm(); el('calendar-editor').open = false; el('calendar-result').textContent = 'Task saved. Its result will be saved here and queued for your selected providers when due. A past date runs now; allow a monitoring cycle, then check delivery status below.';
      } catch (error) { el('calendar-result').textContent = error.message; }
      finally { busy=false; el('calendar-save').disabled=false; await refresh(); }
    });
    el('calendar-tasks').addEventListener('click',async event => {
      const button = event.target.closest('button[data-calendar-action]');
      if (!button || busy) return;
      const task = data.tasks.find(t => t.id === button.dataset.id);
      if (!task) return;
      const action = button.dataset.calendarAction;
      if (action === 'edit') {
        el('calendar-id').value=task.id; el('calendar-title').value=task.title;
        el('calendar-group').value=task.group_id; el('calendar-action').value=task.action;
        el('calendar-start').value=task.start_local; el('calendar-timezone').value=task.timezone;
        el('calendar-repeat').value=task.repeat; el('calendar-note').value=task.note;
        el('calendar-providers').querySelectorAll('input').forEach(input => { input.checked=task.providers.includes(input.value); });
        providerChoices();
        el('calendar-enabled').checked=!!task.enabled; el('calendar-save').textContent='Save changes';
        el('calendar-editor').open = true; el('calendar-title').focus(); return;
      }
      busy=true; button.disabled=true;
      try {
        await api('/'+encodeURIComponent(task.id)+'/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});
        el('calendar-result').textContent = action === 'after_next' ? 'The next occurrence will finish before this task is removed.' : 'Task updated. Previously imported calendar copies are managed in your calendar app.';
      } catch (error) { el('calendar-result').textContent=error.message; }
      finally { busy=false; await refresh(); }
    });
    await refresh();
    setInterval(refresh,15000);
    el('calendar-panel').addEventListener('toggle',() => { if(el('calendar-panel').open) refresh(); });
    // Reuse the existing privacy button without changing main dashboard code.
    el('toggle-addresses').addEventListener('click',render);
    window.addEventListener('pageshow',render);
    window.addEventListener('pagehide',render);
  }
  mount().catch(() => {
    if (el('calendar-events')) el('calendar-events').textContent='Local schedule controls could not load. Monitoring remains available.';
  });
})();
