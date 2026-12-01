const sessionsEl = document.getElementById("sessions");
const messageEl = document.getElementById("message");
const dialog = document.getElementById("bookingDialog");
let selectedSession = null;

function showMessage(text, type="success") {
  messageEl.textContent = text;
  messageEl.className = `message ${type}`;
}
function hideMessage(){ messageEl.className = "message hidden"; }

async function api(url, options={}) {
  const response = await fetch(url, {
    headers: {"Content-Type":"application/json", ...(options.headers||{})},
    ...options
  });
  const body = await response.json().catch(()=>({}));
  if (!response.ok) {
    const detail = body.detail || {};
    throw new Error(detail.message || body.message || `Request failed (${response.status})`);
  }
  return body;
}
function renderSessions(sessions) {
  sessionsEl.innerHTML = "";
  sessions.forEach(s => {
    const percent = Math.min(100, (s.booked/s.capacity)*100);
    const full = s.places_left === 0;
    const card = document.createElement("article");
    card.className = "session-card";
    card.innerHTML = `
      <div class="session-top"><span class="session-code">${s.id}</span>
      <span class="availability ${full?'full':''}">${full?'FULL':`${s.places_left} place${s.places_left===1?'':'s'} left`}</span></div>
      <h3>${escapeHtml(s.title)}</h3>
      <div class="session-meta">Project Day ${s.project_day}<br>${s.start_time} · Local time</div>
      <div class="capacity-track"><div class="capacity-fill" style="width:${percent}%"></div></div>
      <div class="capacity-label">${s.booked} of ${s.capacity} places booked</div>
      <div class="session-actions"><span class="capacity-label">Peer study session</span>
      <button class="button ${full?'button-light':'button-primary'}" ${full?'disabled':''}>${full?'Fully booked':'Book a place'}</button></div>`;
    card.querySelector("button").addEventListener("click", () => openBooking(s));
    sessionsEl.appendChild(card);
  });
}
function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
async function loadSessions() {
  try { renderSessions(await api("/sessions")); }
  catch(e){ showMessage(e.message,"error"); }
}
function openBooking(session) {
  selectedSession = session;
  document.getElementById("sessionId").value = session.id;
  document.getElementById("dialogTitle").textContent = `Book ${session.title}`;
  document.getElementById("dialogMeta").textContent = `Project Day ${session.project_day} · ${session.start_time} · ${session.places_left} place(s) currently available`;
  document.getElementById("alias").value = "";
  dialog.showModal();
}
document.getElementById("bookingForm").addEventListener("submit", async e => {
  e.preventDefault();
  const alias = document.getElementById("alias").value.trim();
  try {
    const result = await api("/bookings",{method:"POST",body:JSON.stringify({sessionId:selectedSession.id,alias})});
    dialog.close();
    showMessage(`Booking confirmed! Your booking ID is ${result.id}. Keep it to cancel later.`);
    await loadSessions();
  } catch(err){ showMessage(err.message,"error"); }
});
document.getElementById("closeDialog").addEventListener("click",()=>dialog.close());
document.getElementById("cancelForm").addEventListener("submit",async e=>{
  e.preventDefault();
  const id=document.getElementById("bookingId").value;
  try {
    const result=await api(`/bookings/${id}/cancel`,{method:"POST"});
    showMessage(result.message || `Booking ${id} cancelled. The place is available again.`);
    document.getElementById("bookingId").value="";
    await loadSessions();
  } catch(err){showMessage(err.message,"error");}
});
document.getElementById("refreshBtn").addEventListener("click",loadSessions);
api("/health").then(()=>document.getElementById("apiStatus").textContent="● API connected")
  .catch(()=>document.getElementById("apiStatus").textContent="● API unavailable");
loadSessions();
