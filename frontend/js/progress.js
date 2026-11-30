document.addEventListener("DOMContentLoaded",()=>{
  QurioApp.init("progress");
  QurioAPI.getProgress().then(progress=>{
    const xp=Number(progress.xp||0),level=Number(progress.level||1),current=xp%100;
    document.getElementById("xpValue").textContent=`${xp} XP`;
    document.getElementById("levelNumber").textContent=level;
    document.getElementById("levelRing").style.background=`conic-gradient(var(--primary) 0 ${current}%,var(--surface-3) ${current}% 100%)`;
    document.getElementById("tasksDone").textContent=progress.tasks_completed;
    document.getElementById("documentsDone").textContent=progress.documents;
    const values=progress.weekly_minutes||[];
    const max=Math.max(1,...values);
    document.getElementById("activityChart").innerHTML=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map((day,i)=>`<div class="chart-bar" style="height:${Math.max(4,Math.round((values[i]||0)/max*100))}%"><span>${day}</span></div>`).join("");
    const unlocked=new Set((progress.achievements||[]).map(item=>item.code));
    const achievements=[
      ["footprints","First Step",unlocked.has("first_task")],
      ["flame","Consistency King",progress.streak>=3],
      ["trophy","Quiz Master",unlocked.has("first_quiz")],
      ["timer","Focus Hero",unlocked.has("focus_sessions")],
      ["telescope","Knowledge Explorer",unlocked.has("five_documents")]
    ];
    document.getElementById("achievementGrid").innerHTML=achievements.map(([icon,name,available])=>`<article class="achievement ${available?"":"locked"}"><span>${QurioApp.icon(icon)}</span><strong style="display:block;margin-top:10px">${name}</strong><small style="color:var(--muted)">${available?"Unlocked":"Not yet unlocked"}</small></article>`).join("");
    if(window.lucide)lucide.createIcons();
  }).catch(error=>{
    document.getElementById("activityChart").innerHTML=QurioApp.errorState(error.message);
  });
});
