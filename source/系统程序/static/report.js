// 数据和图形由Python生成；此处仅管理视图、名单筛选及对话框。
let reportFrame=null;
try{if(window.frameElement&&window.parent.location.origin===location.origin)reportFrame=window.frameElement;}catch{}
if(reportFrame){
  document.body.classList.add('report-embedded');
  const main=document.querySelector('.report-main');
  const resize=()=>{const height=Math.max(300,Math.ceil(main.getBoundingClientRect().height)+4);if(Math.abs(reportFrame.getBoundingClientRect().height-height)>1)reportFrame.style.height=height+'px';};
  new ResizeObserver(resize).observe(main);resize();
}
function showReportDialog(dialog){
  if(reportFrame){
    let rect=reportFrame.getBoundingClientRect();
    let visible=Math.min(rect.bottom,window.parent.innerHeight)-Math.max(rect.top,0);
    if(visible<380){window.parent.scrollBy({top:Math.min(400,380-visible),behavior:'instant'});rect=reportFrame.getBoundingClientRect();}
    const top=Math.max(0,-rect.top)+16,bottom=Math.min(rect.height,window.parent.innerHeight-rect.top)-16,available=Math.max(180,bottom-top);
    Object.assign(dialog.style,{position:'fixed',inset:'auto 14px auto 14px',top:top+'px',margin:'0 auto',maxHeight:available+'px'});
    const scroll=dialog.querySelector('.table-scroll,.organization-scroll');if(scroll)scroll.style.maxHeight=Math.max(100,available-(dialog.classList.contains('box-members')?165:100))+'px';
  }
  dialog.showModal();
}
document.addEventListener('click',event=>{
  const view=event.target.closest('[data-ninebox-view]');
  if(view){const panel=view.closest('.nine-box-panel'),mode=view.dataset.nineboxView;if(!panel||!['count','percentage'].includes(mode))return;panel.dataset.nineboxMode=mode;panel.querySelectorAll('[data-ninebox-panel]').forEach(el=>el.hidden=el.dataset.nineboxPanel!==mode);panel.querySelectorAll('[data-ninebox-view]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.nineboxView===mode)));}
  const members=event.target.closest('[data-box-open]');if(members){event.preventDefault();const dialog=document.getElementById('box-'+members.dataset.boxOpen);if(dialog)showReportDialog(dialog);}
  const org=event.target.closest('[data-org-open]');if(org){event.preventDefault();const dialog=document.getElementById('org-'+org.dataset.orgOpen);if(dialog)showReportDialog(dialog);}
  const close=event.target.closest('[data-box-close]');if(close)close.closest('dialog').close();
});
document.addEventListener('input',event=>{
  if(!event.target.matches('[data-member-search]'))return;
  const container=event.target.closest('dialog,.report-detail-content'),query=event.target.value.trim().toLowerCase();
  container.querySelectorAll('tbody tr').forEach(row=>{const cells=row.querySelectorAll('td'),text=[cells[0]?.textContent,cells[1]?.textContent].join(' ').toLowerCase();row.hidden=!text.includes(query);});
});
