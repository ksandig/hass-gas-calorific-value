import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const source = await readFile(new URL('../../custom_components/gas_calorific_value/frontend/analysis-card.js',import.meta.url),'utf8');
const {GasCalorificAnalysisCard,dateInZone,validateRange,buildInvoice,metricValue,csvText,exportRows,nextInvoiceSection,chartScale,serviceLabels} = await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));

test('dates are local to HA, not the browser; bound inclusive range',()=>{
  assert.equal(dateInZone('Europe/Berlin',new Date('2026-01-01T23:30:00Z')),'2026-01-02');
  assert.equal(dateInZone('America/New_York',new Date('2026-01-01T02:00:00Z')),'2025-12-31');
  assert.equal(validateRange('2026-01-01','2026-01-01','2026-01-01'),true);
  assert.equal(validateRange('2026-01-02','2026-01-01','2026-01-01'),false);
  assert.equal(validateRange('2026-01-01','2026-01-02','2026-01-01'),false);
  assert.equal(validateRange('2020-01-01','2026-01-01','2026-01-01'),false);
});
test('invoice preserves zero, decimal comma and separate meter sections',()=>{
  const d={from:'2026-01-01',to:'2026-02-01',m3:'0',kwh:'',currency:' eur ',net:{work:'12,345',base:'0'},gross:{total:'15.00'},sections:[{from:'2026-01-01',to:'2026-01-10',meter_start:'2000',meter_end:'2000',reading_type:'customer'}]};
  assert.deepEqual(buildInvoice(d),{from:d.from,to:d.to,m3:'0',sections:[{from:'2026-01-01',to:'2026-01-10',reading_type:'customer',meter_start:'2000',meter_end:'2000'}],amounts:{currency:'EUR',net:{work:'12,345',base:'0'},gross:{total:'15.00'}}});
  assert.throws(()=>buildInvoice({...d,m3:'1.234,56'}),/invalidNumber/);
  assert.throws(()=>buildInvoice({...d,currency:'€'}),/invalid_invoice/);
  assert.throws(()=>buildInvoice({...d,m3:'1e2'}),/invalidNumber/);
});
test('missing, zero, known subtotal, and estimate remain different',()=>{
  const b={period:{m3:0,known_m3:0,kwh:null,known_kwh:12,volume_estimated:false,estimated:true},gross:{total:null,known_total:4},estimated:true};
  assert.deepEqual(metricValue(b,'m3'),{strict:0,known:0,estimated:false});
  assert.deepEqual(metricValue(b,'kwh'),{strict:null,known:12,estimated:true});
  assert.deepEqual(metricValue(b,'gross'),{strict:null,known:4,estimated:true});
});
test('CSV escaping, UTF-8 BOM, numeric negatives and nulls',()=>{
  assert.equal(csvText([['"x"','=CMD',' -X',-0.37,0,null]]),'\ufeff"""x""";"\'=CMD";"\' -X";"-0.37";"0";""\r\n');
});
test('quality exports interval details and source events without identifiers',()=>{
  const rows=exportRows('quality',{timezone:'UTC',quality:{coverage:{volume:{seconds:0,missing_seconds:3600,percent:0}},issues:{negative:{seconds:3600,interval_count:1,truncated:false,intervals:[{start_ts:1,end_ts:3601}]}},negative_transitions:{count:1,truncated:false,events:[{previous_sample_ts:0,sample_ts:1,delta_m3:-0.08,affected_start_ts:1,affected_end_ts:3601}]}}});
  assert(rows.some(r=>r[0]===0&&r[2]===-0.08));assert(rows.some(r=>r[0]==='volume'&&r[3]===0));
});


test('native select has an accessible name independent of option captions',()=>{
  const originalDocument=globalThis.document, originalNode=globalThis.Node;
  class Element {
    constructor(tag){this.tag=tag;this.children=[];this.attrs={};this.events={};}
    append(...children){this.children.push(...children);}
    setAttribute(key,value){this.attrs[key]=value;}
    addEventListener(key,handler){this.events[key]=handler;}
  }
  globalThis.Node=Element;
  globalThis.document={createElement:tag=>new Element(tag),createTextNode:text=>text};
  try {
    let changed;
    for(const label of ['Gasdienst','Gas service']){
      const wrapper=GasCalorificAnalysisCard.prototype.select(label,'demo', [['demo','Testdienst'],['other','Second service']],value=>{changed=value;});
      const control=wrapper.children[1];
      assert.equal(control.tag,'select');
      assert.equal(control.attrs['aria-label'],label);
      assert.equal(control.value,'demo');
      assert.deepEqual(control.children.map(option=>option.value),['demo','other']);
      control.events.change({target:{value:'other'}});
      assert.equal(changed,'other');
    }
  } finally {
    if(originalDocument===undefined)delete globalThis.document;else globalThis.document=originalDocument;
    if(originalNode===undefined)delete globalThis.Node;else globalThis.Node=originalNode;
  }
});

test('new invoice sections continue on the next local calendar day without overwriting existing sections',()=>{
  const d={from:'2024-02-01',to:'2024-04-30',sections:[]};
  assert.deepEqual(nextInvoiceSection(d),{from:d.from,to:d.to,reading_type:'unknown'});
  d.sections.push({from:d.from,to:'2024-02-28'});
  assert.equal(nextInvoiceSection(d).from,'2024-02-29');
  d.sections.push({from:'2024-02-29',to:'2024-03-31'});
  assert.equal(nextInvoiceSection(d).from,'2024-04-01');
  d.sections.push({from:'2024-04-01',to:d.to});
  assert.deepEqual(nextInvoiceSection(d),{from:'',to:'',reading_type:'unknown'});
  d.sections.at(-1).to='';
  assert.equal(nextInvoiceSection(d).from,'');
  assert.equal(d.sections[0].to,'2024-02-28');
});
test('chart axis has a shared nice nonnegative scale, including zero and small fractions',()=>{
  assert.deepEqual(chartScale(17),{max:20,ticks:[20,15,10,5,0]});
  assert.deepEqual(chartScale(0),{max:1,ticks:[1,.75,.5,.25,0]});
  for(const n of [.00001,.03,1,2.4,999,1e6]){
    const s=chartScale(n);
    assert(s.max>=n);
    assert.equal(s.ticks[0],s.max);
    assert.equal(s.ticks.at(-1),0);
    assert.equal(s.ticks.length,5);
  }
});
test('service captions use provider names and number only identical labels',()=>{
  const entries=[{title:'Gas',provider_name:'inetz GmbH'},{title:'Gas',provider_name:'MITNETZ GAS'},{title:'Gas',provider_name:'inetz GmbH'},{title:'Test',provider_name:'Manual'},{title:'Old'}];
  assert.deepEqual(serviceLabels(entries,'de','Gasdienst'),['Gas · inetz GmbH (1)','Gas · MITNETZ GAS','Gas · inetz GmbH (2)','Test · Manuell','Old']);
  assert.equal(serviceLabels([entries[3]],'en','Gas service')[0],'Test · Manual');
});
