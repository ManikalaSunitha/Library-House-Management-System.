"use strict";
const app=document.querySelector("#app"), nav=document.querySelector("#nav"), msg=document.querySelector("#message");
let role="", first=false, selected=null, page="", after=0, prior=[], search="", seq=0, receipt=null;
const seen=new Set();
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const lib=id=>"LIB"+String(id).padStart(5,"0");
const date=v=>new Date(v+"T12:00:00").toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric"});
const field=(label,key,type="text",value="",extra="required")=>`<label>${label}<input name="${key}" type="${type}" value="${esc(value)}" ${extra}></label>`;
const form=(id,body,button)=>`<form data-form="${id}">${body}<button>${button}</button></form>`;
const btn=(act,label,id="",style="secondary")=>`<button type="button" class="${style}" data-act="${act}" data-id="${esc(id)}">${label}</button>`;
const panel=(title,body)=>`<section class="panel"><h2>${title}</h2>${body}</section>`;
const route=()=>location.hash.slice(1)||"home";
function navTo(dest){if(route()===dest) render();else location.hash=dest;}
function message(s,error=false){msg.innerHTML=s?`<div class="notice ${error?"error":""}">${esc(s)}</div>`:"";}
async function api(action,form={}){
 const r=await fetch("/api",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action,form})});
 const data=await r.json();if(!data.ok){if(data.expired&&role){role="";first=false;selected=null;receipt=null;seen.clear();navTo("home");}throw Error(data.error||"Request failed.");}return data.result;
}
function navBar(){
 const links=role==="librarian"?[["home","Desk"],["pending","Applications"],["students","Students"],["catalogue","Books"],["ledger","All loans"]]:[["home","My account"],["catalogue","Books"],["history","My history"]];
 nav.innerHTML=role?(first?"":links.map(([id,label])=>`<a href="#${id}" class="${page===id?"active":""}">${label}</a>`).join(""))+'<button data-act="logout">Sign out</button>':"";
}
let recoveryNumber="";
function login(){
 if(page==="forgot")return '<h1>Reset student password</h1>'+panel("Request an email code",form("request_reset",field("Library registration number","registration_number","text",recoveryNumber,"required autocomplete=username")+field("Registered email","email","email","","required autocomplete=email"),"Email reset code")+'<div class="actions"><a class="link" href="#reset">I already have a code</a><a class="link" href="#home">Back to sign-in</a></div>');
 if(page==="reset")return '<h1>Choose a new password</h1>'+panel("Enter your email code",'<p>If the details matched, an eight-digit code will arrive at your registered email. Use the newest code within ten minutes.</p>'+form("complete_reset",field("Library registration number","registration_number","text",recoveryNumber,"required autocomplete=username")+field("Reset code","code","text","","required inputmode=numeric pattern=[0-9]{8} maxlength=8 autocomplete=one-time-code")+field("New password","password","password","","required minlength=10 maxlength=128 autocomplete=new-password")+field("Confirm new password","confirm","password","","required autocomplete=new-password"),"Reset password")+'<div class="actions"><a class="link" href="#forgot">Request another code</a><a class="link" href="#home">Back to sign-in</a></div>');
 if(page==="signup")return '<h1>Student registration</h1>'+panel("Verify your admission",'<p>Use your admission ID and the name on your admission record. Your password is used for student sign-in.</p>'+form("signup",field("Admission student ID","student_id")+memberForm()+field("Choose password (10–128 characters)","password","password","","required minlength=10 maxlength=128 autocomplete=new-password")+field("Confirm password","confirm","password","","required autocomplete=new-password"),"Create library account")+'<a class="link" href="#home">Back to sign-in</a>');
 if(page==="status")return '<h1>Application status</h1>'+panel("Check your request",form("request_status",field("Request reference","request_code")+field("Registration password","password","password"),"Check status")+'<a class="link" href="#home">Back to sign-in</a>');
 const staff=page==="staff";
 return `<div class="login"><section class="welcome"><div><h1>Library House</h1><p>${staff?"Verify applications, manage memberships and record book loans.":"Your membership, borrowed books and return dates in one place."}</p></div><div class="spines" aria-hidden="true">${"<i></i>".repeat(8)}</div></section><section class="signin"><div class="switch"><a class="${staff?"":"active"}" href="#home">Student</a><a class="${staff?"active":""}" href="#staff">Librarian</a></div><h2>${staff?"Librarian sign-in":"Student sign-in"}</h2>${form("login",(staff?"":field("Registration number","registration_number","text","","required placeholder='LIB00001' autocomplete='username'"))+field("Password","password","password","","required autocomplete='current-password'"),"Sign in")}<p class="muted">${staff?"Use the librarian password set on the library server.":"Sign in with your library registration number and chosen password."}</p>${staff?"":'<div class="actions"><a href="#forgot">Forgot password?</a> · <a href="#signup">Register for membership</a> · <a href="#status">Check application</a></div>'}</section></div>`;
}
const plan=n=>`<label>Membership plan<select name="membership_duration"><option value="6" ${n===6?"selected":""}>6 months</option><option value="12" ${n===12?"selected":""}>12 months</option></select></label>`;
function memberForm(p={}){return field("Full name","full_name","text",p.full_name)+field("Phone number","contact_number","tel",p.phone)+field("Email","email","email",p.email)+field("Address","address","text",p.address)+plan(p.membership_duration);}
function findForm(){return panel("Find a membership","<p>Enter any two matching details.</p>"+form("find",field("Registration number","registration_number","text","","")+field("Phone number","phone","tel","","")+field("Email","email","email","",""),"Find student"));}
function staffHome(){return '<h1>Library desk</h1><div class="grid">'+findForm()+panel("Desk services",'<p>Review admission requests, or find a student to update membership and issue, renew or return a copy.</p><div class="actions"><a class="link" href="#pending">Review applications →</a><a class="link" href="#students">Student directory →</a></div>')+'</div>';}
function details(p){return "<dl>"+[["Admission ID",p.student_id||"Awaiting link"],["Registration",p.registration_number],["Name",p.full_name],["Email",p.email],["Phone",p.phone],["Address",p.address],["Joined",date(p.registered)],["Plan",p.membership_duration+" months"],["Expires",date(p.expires)]].map(([k,v])=>`<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")+"</dl>";}
function credential(p,temp){receipt=p;return panel("Give these details to the student",`<p>Registration number <strong>${esc(p.registration_number)}</strong></p><p>Temporary password <strong class="secret">${esc(temp)}</strong></p><p>Shown once. The student chooses a new password on first sign-in.</p>${btn("receipt","Download membership receipt")} ${btn("open","Open student account",p.id)}`);}
function alertBlock(ls){
 return ls.filter(x=>x.days_left<=2).map(x=>`<div class="alert" role="status"><b>${x.days_left===0?"Due today":x.days_left>0?"Due in "+x.days_left+(x.days_left===1?" day":" days"):"Overdue"} · ${esc(x.title)}</b><br>${x.days_left===0?"Visit the librarian today to return or renew.":x.days_left>0?`Return by ${esc(date(x.due_on))} or ask the librarian about renewal.`:`Due ${esc(date(x.due_on))} · Current fine ₹${esc(x.fine)}`}</div>`).join("");
}
function desktopAlerts(ls,profile){if(role!=="student"||!("Notification" in window)||Notification.permission!=="granted")return;
 if(profile&&profile.membership_days>=0&&profile.membership_days<=10){const key="plan/"+profile.registration_number+"/"+profile.membership_days;if(!seen.has(key)){seen.add(key);try{new Notification("Membership expiry reminder",{body:"Your plan expires "+date(profile.expires),tag:key});}catch(e){}}}
 for(const x of ls.filter(x=>x.days_left>=0&&x.days_left<=2)){const key=x.loan_id+"/"+x.due_on+"/"+x.days_left;if(seen.has(key))continue;seen.add(key);try{new Notification(x.days_left===0?"Book due today":"Book due soon",{body:x.title,tag:key});}catch(e){/* In-page alerts remain available. */}}}
function dashboard(data){
 const p=data.profile,ls=data.open,staff=role==="librarian";receipt=p;
 const loans=ls.length?ls.map(x=>`<div class="loan"><b>${esc(x.title)}</b><span>Copy ${x.copy_id} · Due ${esc(date(x.due_on))} · ₹${x.fine} fine</span><div class="actions">${staff&&!x.renewed_on&&x.days_left>=0&&p.membership_status==="Active"?btn("renew","Renew 10 days",x.loan_id):""}${staff?btn("return","Record return",x.loan_id):""}</div></div>`).join(""):"<p>No books currently on loan.</p>";
 const stats=[["Membership",p.membership_status],["Plan expires",date(p.expires)],["Books on loan",ls.length+" / 3"],["Assessed fines","₹"+data.total_fines]];
 return `<h1>${esc(p.full_name)}</h1><div class="tag">${esc(p.registration_number)}</div><div class="stats">${stats.map(([k,v])=>`<div class="stat"><span>${k}</span><b>${esc(v)}</b></div>`).join("")}</div>${p.membership_days<=10?'<div class="alert"><b>'+(p.membership_days<=0?"Membership expired":"Membership expires in "+p.membership_days+(p.membership_days===1?" day":" days"))+"</b> · "+date(p.expires)+"</div>":""}${alertBlock(ls)}<div class="grid">${panel("Current loans",loans+'<div class="actions"><a class="link" href="#catalogue">Browse books →</a><a class="link" href="#history">Loan history →</a></div>')}${panel("Membership details",details(p)+btn("receipt","Download receipt")+(staff?" "+btn("edit","Edit student",p.id)+" "+btn("reset","Issue new access",p.id):""))}</div>${staff?panel("Issue a book by ID",form("checkout",field("Unique numeric copy ID","item","number","","required min=1"),"Issue to "+esc(p.registration_number))):""}${!staff&&"Notification" in window&&Notification.permission==="default"?btn("notify","Enable browser due-date alerts"):""}`;
}
function list(data,headers,makeRow,key){
 const body=data.items.length?`<div class="scroll"><table><thead><tr>${headers.map(h=>"<th>"+h+"</th>").join("")}</tr></thead><tbody>${data.items.map(makeRow).join("")}</tbody></table></div>`:"<p>No matching records.</p>";
 return body+'<div class="actions">'+(prior.length?btn("previous","Previous page"):"")+(data.more?btn("next","Next page",data.items.at(-1)[key]):"")+"</div>";
}
const tr=cells=>"<tr>"+cells.map(s=>"<td>"+s+"</td>").join("")+"</tr>";
async function render(){
 const stamp=++seq;const next=route();if(next!==page){prior=[];after=0;search="";}page=next;navBar();
 try{
 let html,alerts=[],alertProfile=null;
 if(!role)html=login();
 else if(first)html=panel("Choose your student password",form("password",field("New password (10–128 characters)","password","password","","required minlength=10 maxlength=128 autocomplete='new-password'")+field("Confirm password","confirm","password","","required autocomplete='new-password'"),"Save and open my account"));
 else if(page==="pending"&&role==="librarian"){const d=await api("pending",{cursor:after||""});html="<h1>Admission applications</h1>"+panel("Awaiting verification",list(d,["Admission ID","Student","Email","Request",""],r=>tr([esc(r.student_id),esc(r.full_name),esc(r.email),esc(r.request_code),btn("review","Review",r.request_code)]),"request_code"));}
 else if(page==="students"&&role==="librarian"){const d=await api("directory",{after});html="<h1>Students</h1>"+panel("Directory",list(d,["Registration","Student","Email","Phone",""],r=>tr([lib(r.id),esc(r.full_name),esc(r.email),esc(r.phone),btn("open","Open",r.id)]),"id"));}
 else if(page==="catalogue"){const d=await api("catalogue",{after,search});html="<h1>Book catalogue</h1>"+panel("Find a copy",form("search",field("Title or author","search","search",search,""),"Search")+list(d,["Copy","Title","Author","Availability",""],r=>tr([r.copy_id,esc(r.title),esc(r.author),r.available?"Available":"On loan",r.available&&role==="librarian"&&selected?btn("borrow","Borrow",r.copy_id):""]),"copy_id")+(role==="librarian"?(selected?"<p>Issuing to "+lib(selected)+".</p>":"<p>Open a student account first to issue a copy.</p>"):""))+(role==="librarian"?panel("Add a book copy",form("add_copy",field("Title","title")+field("Author","author"),"Add copy")):"");}
 else if(page==="history"||page==="ledger"&&role==="librarian"){if(page==="history"&&role==="librarian"&&!selected){navTo("students");return;}const d=await api(page,{member:selected,after});html="<h1>"+(page==="ledger"?"Library loan ledger":"Loan history")+"</h1>"+panel("Loan records",list(d,["Student","Book","Borrowed","Due","Renewed","Returned","Fine"],r=>tr([esc(r.full_name)+" · "+lib(r.registration_id),esc(r.title),date(r.borrowed_on),date(r.due_on),r.renewed_on?date(r.renewed_on):"—",r.returned_on?date(r.returned_on):"On loan","₹"+r.fine]),"loan_id"));}
 else if(page==="member"&&selected&&role==="librarian"||role==="student"){const d=await api("overview",{member:selected});html=dashboard(d);alerts=d.open;alertProfile=d.profile;}
 else html=staffHome();
 if(stamp===seq){app.innerHTML=html;desktopAlerts(alerts,alertProfile);}
 }catch(e){if(stamp===seq){message(e.message,true);app.innerHTML=btn("refresh","Try again");}}
}
async function refreshLogin(){try{const who=await api("me");role=who.role;first=who.first_login;}catch(e){role="";}await render();}
app.addEventListener("submit",async e=>{
 e.preventDefault();const f=e.target,kind=f.dataset.form,v=Object.fromEntries(new FormData(f)),submit=f.querySelector("button");submit.disabled=true;message("");
 try{
 if(kind==="signup"){if(v.password!==v.confirm)throw Error("Passwords must match.");const d=await api(kind,v);app.innerHTML=panel(d.registration_number?"Membership created":"Admission review required",d.registration_number?"<p>Your library registration number is <strong>"+esc(d.registration_number)+"</strong>. Sign in with the password you chose.</p><a href='#home'>Student sign-in</a>":"<p>Keep your request reference <strong>"+esc(d.request_code)+"</strong>. Ask the librarian to verify your admission details. Use your chosen password to check your request.</p><a href='#status'>Check application</a>");return;}
 if(kind==="request_status"){const d=await api(kind,v);message(d.registration_number?"Approved. Your registration number is "+d.registration_number:"Still waiting for admission verification.");return;}
 if(kind==="approve"){const d=await api(kind,v);message("Verified and approved: "+d.registration_number);await render();return;}
 if(kind==="request_reset"){await api(kind,v);recoveryNumber=v.registration_number.trim().toUpperCase();navTo("reset");return;}
 if(kind==="complete_reset"){if(v.password!==v.confirm)throw Error("The two passwords must match.");const d=await api(kind,v);recoveryNumber="";app.innerHTML=panel("Password updated","<p>"+esc(d.message)+"</p><a class='link' href='#home'>Student sign-in →</a>");return;}
 if(kind==="login"){await api("login",{...v,role:page==="staff"?"librarian":"student"});location.hash="home";await refreshLogin();return;}
 if(kind==="password"){if(v.password!==v.confirm)throw Error("The two passwords must match.");await api("password",v);first=false;navTo("home");return;}
 if(kind==="search"){after=0;prior=[];search=v.search;await render();return;}
 if(kind==="find"){const d=await api("find",v);selected=d.profile.id;navTo("member");return;}
 if(kind==="edit"){await api("edit",{...v,member:selected});message("Student details saved.");navTo("member");return;}
 if(kind==="checkout"){const d=await api("borrow",{member:selected,item:v.item});message(d.message);await render();return;}
 if(kind==="add_copy"){const d=await api("add_copy",v);message(d.message);await render();}
 }catch(err){message(err.message,true);}finally{submit.disabled=false;}
});
document.addEventListener("click",async e=>{
 const b=e.target.closest("button[data-act]");if(!b)return;const a=b.dataset.act,id=Number(b.dataset.id);message("");b.disabled=true;
 try{
 if(a==="refresh"){await render();return;}
 if(a==="logout"){await api("logout");role="";first=false;selected=null;receipt=null;seen.clear();navTo("home");return;}
 if(a==="open"){selected=id;navTo("member");return;}
 if(a==="notify"){const p=await Notification.requestPermission();message(p==="granted"?"Browser alerts enabled.":"Due dates will still appear in your account.");await render();return;}
 if(a==="review"){app.innerHTML=panel("Verify admission",form("approve",field("Request reference","request_code","text",b.dataset.id,"readonly")+"<p>Compare the request with the official admission record. Enter corrected details only after verifying the student in person.</p>"+field("Verified admission ID (optional correction)","student_id","text","","")+field("Verified name (optional correction)","full_name","text","",""),"Approve matched student"));return;}
 if(a==="next"||a==="previous"){if(a==="next"){prior.push(after);after=page==="pending"?b.dataset.id:id;}else after=prior.pop()||0;await render();return;}
 if(a==="receipt"&&receipt){const p=receipt,txt=["Library House · Membership receipt",p.registration_number,p.full_name,p.address,p.phone,p.email,"Plan: "+p.membership_duration+" months","Joined: "+p.registered,"Expires: "+p.expires].join("\n");const url=URL.createObjectURL(new Blob([txt],{type:"text/plain;charset=utf-8"}));const link=document.createElement("a");link.href=url;link.download=p.registration_number+"-receipt.txt";link.click();setTimeout(()=>URL.revokeObjectURL(url),3000);return;}
 if(a==="edit"){app.innerHTML=panel("Edit student",form("edit",memberForm(receipt)+"<p>Changing the plan recalculates expiry from the original joining date.</p>","Save changes"));return;}
 if(a==="reset"){if(!confirm("Issue a new temporary password and sign this student out?"))return;const sid=receipt.student_id||prompt("Enter the verified admission ID for this existing member.");if(!sid)return;const d=await api("access",{member:selected,student_id:sid});app.innerHTML=credential(receipt,d.temporary);return;}
 if(["borrow","renew","return"].includes(a)){if(!confirm(({borrow:"Borrow this copy",renew:"Extend this loan by 10 days",return:"Confirm this book has been returned"})[a]+(role==="librarian"?" for "+lib(selected):"")+"?"))return;const d=await api(a,{member:selected,item:id});message(d.message);await render();}
 }catch(err){message(err.message,true);}finally{b.disabled=false;}
});
window.addEventListener("hashchange",()=>{message("");render();});
setInterval(()=>{if(role==="student"&&!first&&page==="home"&&!document.hidden)render();},30000);
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&role==="student"&&!first&&page==="home")render();});
refreshLogin();

