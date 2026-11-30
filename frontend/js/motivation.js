document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("motivation");
  const quotes=[
    ["Small progress every day creates extraordinary results.","Use a short, repeatable study session instead of waiting for perfect conditions."],
    ["You do not have to be perfect. You just have to keep going.","Return to the material after a pause; consistency matters more than a flawless run."],
    ["Your future self will thank you for what you study today.","Choose one concept, understand it deeply, and make it easier to retrieve later."],
    ["One focused hour can change your entire day.","Remove distractions and give one important question your full attention."]
  ];
  let index=new Date().getDate()%quotes.length;
  QurioAPI.getDailyMotivation().then(data=>{
    quotes[index]=[data.quote,data.reflection];
    show();
  }).catch(error=>QurioApp.toast(error.message,"error"));
  function show(){document.getElementById("boostQuote").textContent=`“${quotes[index][0]}”`;document.getElementById("boostExplanation").textContent=quotes[index][1]}
  show();
  document.getElementById("randomBoost").addEventListener("click",()=>{let next=index;while(next===index)next=Math.floor(Math.random()*quotes.length);index=next;show();QurioApp.toast("A fresh boost for you")});
  document.getElementById("copyBoost").addEventListener("click",async()=>{try{await navigator.clipboard.writeText(`${quotes[index][0]} ${quotes[index][1]}`);QurioApp.toast("Quote copied","success")}catch{QurioApp.toast("Could not access the clipboard","error")}});
  document.getElementById("saveBoost").addEventListener("click",()=>{const saved=JSON.parse(localStorage.getItem("qurio-favourite-quotes")||"[]");if(!saved.includes(quotes[index][0]))saved.push(quotes[index][0]);localStorage.setItem("qurio-favourite-quotes",JSON.stringify(saved));QurioApp.toast("Quote saved","success")});
});
