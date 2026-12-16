const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

test('schedule form submits selected provider, defaults to report, and renders safe delivery status', async () => {
  const nodes = new Map();
  function node(id) {
    if (!nodes.has(id)) nodes.set(id, {value:'', innerHTML:'', children:[], listeners:{},
      addEventListener(type,fn) { this.listeners[type]=fn; },
      querySelectorAll(selector) { return id==='calendar-providers' ? inputs.filter(i => !selector.includes(':checked') || i.checked) : []; },
      querySelector() { return {scrollTop:0}; }});
    return nodes.get(id);
  }
  const inputs = ['discord','slack','telegram','twilio'].map(value => ({value,checked:false,parentElement:{querySelector:()=>({textContent:''})}}));
  const data = {groups:[{id:'home',name:'Home'}],tasks:[],destinations:[{provider:'discord',enabled:true,groups:['home']}],history:[
    {id:1,title:'<script>bad</script>',group_name:'Home',scheduled_for:1,ran_at:2,state:'completed',message:'ready',report:null,
      deliveries:[{provider:'discord',state:'accepted',detail:'Provider accepted'}]}]};
  node('calendar-providers').children=[{}];
  node('calendar-group').value='home';
  const requests=[];
  const context=vm.createContext({Date,Intl,AbortSignal,encodeURIComponent,
    addressPrivacy:{screen:v=>v},location:{replace:()=>{}},setInterval:()=>{},
    window:{addEventListener:()=>{}},
    document:{getElementById:node,querySelectorAll:s=>s==='#calendar-providers input' ? inputs : []},
    fetch:async (url,options) => {
      requests.push({url,options});
      return {ok:true,status:200,text:async()=>'',json:async()=>data};
    }});
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../app/static/calendar.js'),'utf8'),context);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(node('calendar-action').value,'report');
  assert.equal(inputs[0].disabled,false);
  assert.equal(inputs[1].disabled,true);
  assert.match(node('calendar-history').innerHTML,/discord: accepted/);
  assert.doesNotMatch(node('calendar-history').innerHTML,/<script>/);
  inputs[0].checked=true;
  node('calendar-title').value='Midmonth report';
  await node('calendar-form').listeners.submit({preventDefault(){}});
  const posted=requests.find(r=>r.options?.method==='POST');
  const payload=JSON.parse(posted.options.body);
  assert.equal(payload.action,'report');
  assert.deepEqual(payload.providers,['discord']);
  assert.match(node('calendar-result').textContent,/queued/);
});
