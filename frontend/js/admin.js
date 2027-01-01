document.addEventListener("DOMContentLoaded",()=>{
  QurioApp.init("admin");
  QurioAPI.getAdminSummary().then(summary=>{
    const items=[
      ["Users","users",summary.users],["Active sessions","monitor",summary.active_sessions],
      ["Documents","files",summary.documents],["Quizzes","clipboard-check",summary.quizzes],
      ["Classrooms","graduation-cap",summary.classrooms],["Security events","shield-check",summary.security_events],
      ["Community questions","messages-square",summary.community_questions],
    ];
    document.getElementById("adminStats").innerHTML=items.map(([label,icon,value])=>`<article class="card stat-card"><div><span class="stat-label">${label}</span><strong class="stat-value">${value}</strong></div><span class="stat-icon">${QurioApp.icon(icon)}</span></article>`).join("");if(window.lucide)lucide.createIcons();
  }).catch(error=>{document.getElementById("adminStats").innerHTML=`<article class="card" style="grid-column:1/-1"><div class="card-body">${QurioApp.errorState(error.status===403?"Administrator role required.":error.message)}</div></article>`});
});
