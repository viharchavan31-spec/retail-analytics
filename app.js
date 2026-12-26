const $ = id => document.getElementById(id);
const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const fmt = n => n.toLocaleString('en-IN',{maximumFractionDigits:2});
const money = n => '₹'+fmt(n);
const pct = n => n == null ? '—' : n+'%';
const show = (key,n) => key==='churn'?pct(n):key==='revenue'?money(n):fmt(n);
let report, revision = 0;
function trend(){
  const series = report.monthly;
  const key = $('metric').value;
  const max = Math.max(1,...series.map(d=>d[key] || 0));
  const peak = series.reduce((p,d)=>d[key]!=null && (p==null || d[key]>p[key]) ? d : p,null);
  $('plot').replaceChildren();
  function select(d,i){
    $('detail').textContent = months[i]+' · '+show(key,d[key])+'   /   '+fmt(d.buyers)+' unique buyers';
    [...$('plot').children].forEach((b,j)=>b.setAttribute('aria-pressed',i===j));
  }
  series.forEach((d,i)=>{
    const b = document.createElement('button');
    b.title = months[i]+' · '+show(key,d[key]);
    b.setAttribute('aria-label',b.title);
    b.innerHTML = '<span><i></i></span>'+months[i];
    b.querySelector('i').style.height = (d[key]||0)/max*100+'%';
    b.onclick = b.onfocus = b.onmouseenter = ()=>select(d,i);
    $('plot').append(b);
  });
  select(peak||series[0],Math.max(0,series.indexOf(peak)));
}
function render(){
  const {monthly, categories, total:t, audit:a} = report;
  const peak = monthly.reduce((a,b)=>a.revenue>b.revenue?a:b);
  const cards = [['Total revenue',money(t.revenue),'Gross sales'],['Orders',fmt(t.orders),'Average · '+ money(t.orders?t.revenue/t.orders:0)],
    ['Unique customers',fmt(t.customers),'Across selected year'],['December inactivity',pct(monthly[11].churn),'90-day churn estimate']];
  $('stats').innerHTML = cards.map(([name,value,hint])=>'<div class="panel"><p>'+name+'</p><strong>'+value+'</strong><small>'+hint+'</small></div>').join('');
  $('ranking').innerHTML = categories.map(c=>{
    const share = (100*c.revenue/t.revenue).toFixed(1);
    return '<div class="spread"><b>'+c.category+'</b><span>'+share+'%</span></div><div class="track"><i style="width:'+share+'%"></i></div><small>'+money(c.revenue)+' · '+fmt(c.units)+' units</small>';
  }).join('') || 'No sales';
  $('rows').innerHTML = monthly.map((d,i)=>'<tr><td>'+months[i]+(d===peak?' <span class="tag">Peak sales</span>':'')+'</td><td>'+money(d.revenue)+'</td><td class="'+(d.growth<0?'loss':'')+'">'+(d.growth>0?'+':'')+pct(d.growth)+'</td><td>'+fmt(d.orders)+'</td><td>'+fmt(d.buyers)+'</td><td>'+pct(d.churn)+'</td></tr>').join('');
  $('audit').textContent = fmt(a.raw)+' raw records. Removed '+a.duplicates+' duplicates and '+a.dropped+' invalid records. Replaced '+a.imputed+' missing prices and '+a.outliers+' extreme prices with category medians.';
  trend();
}
async function load(){
  const id = ++revision;
  $('save').disabled = true;
  $('error').textContent = '';
  try{
    const filters = new URLSearchParams(new FormData($('filters')));
    const response = await fetch('/api?'+filters);
    const data = await response.json();
    if(id!==revision) return;
    if(!response.ok) throw Error(data.error);
    report = data; render(); $('results').hidden = false; $('save').disabled = false;
  }catch(err){ if(id===revision){$('error').textContent = err.message; $('results').hidden = true;} }
}
$('save').onclick = ()=>{
  const keys = ['m','revenue','growth','orders','buyers','churn'];
  const csv = ['month,revenue_inr,growth_pct,orders,buyers,inactivity_pct',...report.monthly.map(d=>keys.map(k=>d[k]).join(','))].join('\r\n');
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([csv],{type:'text/csv'}));
  link.download = 'sales-'+[...new FormData($('filters')).values()].join('-')+'.csv';
  link.click(); setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
$('filters').onchange = load;
$('filters').onreset = ()=>setTimeout(load,0);
$('metric').onchange = trend;
load();
