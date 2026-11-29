document.addEventListener("DOMContentLoaded",()=>{
  QurioApp.init("progress");
  const local=QurioApp.getLocalProgress(),xp=Number(local.xp||0),level=Math.floor(xp/100)+1,current=xp%100;
  document.getElementById("xpValue").textContent=`${xp} XP`;
  document.getElementById("levelNumber").textContent=level;
  document.getElementById("levelRing").style.background=`conic-gradient(var(--primary) 0 ${current}%,var(--surface-3) ${current}% 100%)`;
  Promise.allSettled([QurioAPI.listTasks(),QurioAPI.listDocuments()]).then(([tasksR,docsR])=>{
    const tasks=tasksR.status==="fulfilled"?tasksR.value:null,docs=docsR.status==="fulfilled"?docsR.value:null;
    document.getElementById("tasksDone").textContent=tasks?tasks.filter(t=>t.completed||t.status==="completed").length:"—";
    document.getElementById("documentsDone").textContent=docs?docs.length:"—";
  });
  const values=local.weeklyActivity||[20,35,28,46,32,58,40];
  document.getElementById("activityChart").innerHTML=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map((day,i)=>`<div class="chart-bar" style="height:${values[i]}%"><span>${day}</span></div>`).join("");
  const achievements=[
    ["footprints","First Step",Boolean(local.firstTask)],
    ["flame","Consistency King",Boolean(local.streak>=3)],
    ["trophy","Quiz Master",Boolean(local.quizPerfect)],
    ["timer","Focus Hero",Boolean(local.focusSessions>=5)],
    ["telescope","Knowledge Explorer",Boolean(local.documentsStudied>=5)]
  ];
  document.getElementById("achievementGrid").innerHTML=achievements.map(([icon,name,unlocked])=>`<article class="achievement ${unlocked?"":"locked"}"><span>${QurioApp.icon(icon)}</span><strong style="display:block;margin-top:10px">${name}</strong><small style="color:var(--muted)">${unlocked?"Unlocked":"Not yet unlocked"}</small></article>`).join("");
  if(window.lucide)lucide.createIcons();
});
