/* Gas Calorific Value – optional, dependency-free Lovelace analysis dashboard. */
const NS = "gas_calorific_value/analysis/";
const TEXT = {
  en: {
    title:"Gas analysis",
    overview:"Consumption & costs",
    invoice:"Invoice comparison",
    quality:"Data quality",
    service:"Gas service",
    from:"From",
    to:"To",
    interval:"Resolution",
    day:"Day",
    week:"Week",
    month:"Month",
    year:"Year",
    compare:"Compare dates",
    reference:"Reference period",
    primary:"Selected period",
    load:"Calculate",
    refresh:"Refresh services",
    loading:"Loading…",
    empty:"No gas services with energy conversion are available to this account.",
    unavailable:"No successful measurement yet.",
    ready:"Select dates and calculate.",
    stale:"Stale data – refresh the integration before relying on these results.",
    ongoing:"Current day ends at the last completed recorder hour.",
    estimated:"Estimated",
    partial:"Known subtotal",
    missing:"Unavailable",
    volume:"Volume (m³)",
    energy:"Energy (kWh)",
    gross:"Gross",
    net:"Net",
    vat:"VAT",
    work:"Work charge",
    base:"Base charge",
    total:"Total",
    costs:"Accrued costs",
    raw:"Work cost as entered",
    chart:"Consumption history",
    metric:"Chart value",
    date:"Period",
    value:"Value",
    status:"Status",
    measurementStatus:"Measurement status",
    manual:"Manual",
    countSingle:"Interval",
    difference:"Difference (HA − reference)",
    percent:"Difference (%)",
    equal:"Differences require complete periods of equal calendar length. DST can change elapsed hours.",
    unequal:"Periods are not equal in length or are unfinished; differences are suppressed.",
    warning:"Accrued values only; not a forecast or binding invoice. No payments, credits or other fees.",
    terms:"Configure billing terms (price basis, base charge and VAT) in the integration options.",
    noTerms:"No billing terms configured.",
    noPrice:"No work-price schedule configured.",
    csv:"Export CSV",
    json:"Export JSON",
    exportNote:"Downloads locally; invoice exports can contain entered readings.",
    inputNote:"Optional bill amounts before payments or credits; use decimal comma or point without grouping. Dates are inclusive.",
    invoiceTotals:"Reported invoice totals",
    bill:"Invoice",
    measured:"Home Assistant",
    known:"Known HA amount",
    currency:"Invoice currency (ISO code)",
    sections:"Invoice sections",
    add:"Add section",
    remove:"Remove",
    startMeter:"Opening reading (m³)",
    endMeter:"Closing reading (m³)",
    calorific:"Calorific value (kWh/m³)",
    correction:"Correction factor",
    reading:"Reading type",
    operator:"Operator",
    customer:"Customer",
    estimatedReading:"Estimated",
    extrapolated:"Extrapolated",
    unknown:"Unknown",
    clear:"Clear invoice",
    sectionsNote:"Use a separate section for each meter or billing interval. Entries are not saved.",
    calculated:"Calculated invoice references",
    source:"Reference source",
    formula:"Formula energy",
    readingDelta:"Reading difference",
    sectionCoverage:"Section coverage (days)",
    reported:"Reported",
    derived:"Derived from sections",
    components:"Sum of components",
    invoice_formula:"Invoice formula",
    reading_delta:"Meter readings",
    complete:"Complete",
    incomplete_measurement:"Incomplete measurement",
    missing_invoice_value:"No invoice value",
    currency_mismatch:"Currency mismatch",
    incomplete:"Incomplete",
    no_elapsed:"No elapsed time",
    coverage:"Coverage",
    ledger:"Ledger",
    work_price:"Work costs",
    billing_work:"Billed work",
    billing_base:"Base charges",
    price_schedule:"Price schedule",
    terms_schedule:"Billing terms",
    duration:"Duration (h)",
    count:"Intervals",
    events:"Negative source transitions",
    sample:"Sample time (UTC)",
    delta:"Difference (m³)",
    details:"Details",
    limited:"Details limited – narrow the date range. Counts are complete.",
    qualityNote:"Categories can overlap. No automatic corrections. All interval timestamps use the service time zone; sample timestamps are UTC.",
    uncovered:"Missing recorder coverage",
    gap:"Interpolated recorder gap",
    negative:"Negative source delta",
    invalid_volume:"Invalid volume",
    missing_factor:"Missing calorific value",
    invalid_energy:"Invalid energy",
    boundary_interpolation:"Interpolated time boundary",
    month_boundary_estimate:"Estimated month boundary",
    unpriced:"Missing work price",
    missing_billing_terms:"Missing billing terms",
    noIssues:"No issues in this range.",
    errors:"Calculation failed. Check dates, input and service availability, then retry.",
    analysis_busy:"Analysis busy; retry shortly.",
    analysis_unavailable:"Analysis unavailable; try refreshing the integration.",
    invalid_date_range:"Invalid dates or too many chart points; choose a shorter range or coarser resolution.",
    invalid_invoice:"Check invoice fields and non-overlapping sections.",
    not_found:"Service unavailable or not readable.",
    invalid_format:"Invalid input.",
    yearToDate:"This year",
    monthToDate:"This month",
    lastYear:"Last year",
    historical:"Available since",
    noValues:"No usable values in this range.",
    section:"Section",
    invoiceGap:"Sections do not cover the full bill; entered totals remain independent.",
    mismatch:"Invoice currency differs from the configured currency; monetary differences unavailable.",
    billedFormulaDiff:"Reported minus calculated energy (kWh)",
    sumDiff:"Reported minus section totals",
    elapsed:"Elapsed hours",
    basis:"Price basis",
    update:"Update",
    comparison:"Comparison",
    timeZone:"Time zone",
    noResult:"Calculate to see results.",
    truncation:"Truncated",
    selected:"Selected service",
    resetNote:"Changing service clears invoice inputs and previous results.",
    invalidNumber:"Use unsigned decimals without grouping (up to 9 integer and 6 decimal digits).",
    estimateLegend:"≈ estimated · † known subtotal · — unavailable",
    netTotal:"Net total",
    grossTotal:"Gross total",
    costBasis:"Cost basis",
    download:"Export",
    qualityMissing:"Missing",
    formulaNote:"Reported amounts and calculated references are displayed separately.",
    invoiceDate:"Invoice dates",
    applyDates:"Use selected dates",
    days:"days",
    rawDelta:"Whole source delta; not a physical meter reading.",
    invoiceInput:"Invoice data",
    returned:"Calculated at",
    noChart:"No values to chart.",
  },
  de: {
    title:"Gasanalyse",
    overview:"Verbrauch & Kosten",
    invoice:"Rechnungsvergleich",
    quality:"Datenqualität",
    service:"Gasdienst",
    from:"Von",
    to:"Bis",
    interval:"Auflösung",
    day:"Tag",
    week:"Woche",
    month:"Monat",
    year:"Jahr",
    compare:"Vergleichszeitraum",
    reference:"Vergleichszeitraum",
    primary:"Gewählter Zeitraum",
    load:"Berechnen",
    refresh:"Dienste aktualisieren",
    loading:"Wird geladen…",
    empty:"Für dieses Konto ist kein Gasdienst mit Energieumrechnung verfügbar.",
    unavailable:"Noch keine erfolgreiche Messwertberechnung.",
    ready:"Zeitraum auswählen und berechnen.",
    stale:"Veralteter Datenstand – Integration vor der weiteren Auswertung aktualisieren.",
    ongoing:"Der heutige Tag endet mit der letzten abgeschlossenen Recorder-Stunde.",
    estimated:"Geschätzt",
    partial:"Bekannter Teilbetrag",
    missing:"Nicht verfügbar",
    volume:"Volumen (m³)",
    energy:"Energie (kWh)",
    gross:"Brutto",
    net:"Netto",
    vat:"MwSt.",
    work:"Arbeitspreiskosten",
    base:"Grundpreis",
    total:"Gesamt",
    costs:"Aufgelaufene Kosten",
    raw:"Arbeitskosten wie eingegeben",
    chart:"Verbrauchsverlauf",
    metric:"Diagrammwert",
    date:"Zeitraum",
    value:"Wert",
    status:"Status",
    measurementStatus:"Messdatenstatus",
    manual:"Manuell",
    countSingle:"Intervall",
    difference:"Abweichung (HA − Referenz)",
    percent:"Abweichung (%)",
    equal:"Abweichungen erfordern gleich lange, abgeschlossene Zeiträume. Die Zeitumstellung kann die Stundenzahl verändern.",
    unequal:"Zeiträume sind unterschiedlich lang oder noch nicht abgeschlossen; keine Abweichungsberechnung.",
    warning:"Nur aufgelaufene Werte; keine Prognose oder verbindliche Rechnung. Ohne Abschläge, Guthaben und weitere Gebühren.",
    terms:"Abrechnungsbedingungen (Preisbasis, Grundpreis und MwSt.) in den Integrationsoptionen konfigurieren.",
    noTerms:"Keine Abrechnungsbedingungen hinterlegt.",
    noPrice:"Keine Arbeitspreishistorie hinterlegt.",
    csv:"CSV exportieren",
    json:"JSON exportieren",
    exportNote:"Lokaler Download; Rechnungsexporte können eingegebene Zählerstände enthalten.",
    inputNote:"Optionale Rechnungsbeträge vor Abschlägen oder Guthaben; Dezimalpunkt oder -komma ohne Tausendertrennzeichen. Beide Datumsgrenzen inklusive.",
    invoiceTotals:"Rechnungswerte laut Beleg",
    bill:"Rechnung",
    measured:"Home Assistant",
    known:"Bekannter HA-Teilwert",
    currency:"Rechnungswährung (ISO-Code)",
    sections:"Abrechnungsabschnitte",
    add:"Abschnitt hinzufügen",
    remove:"Entfernen",
    startMeter:"Zählerstand alt (m³)",
    endMeter:"Zählerstand neu (m³)",
    calorific:"Brennwert (kWh/m³)",
    correction:"Zustandszahl",
    reading:"Ableseart",
    operator:"Netzbetreiber",
    customer:"Kunde",
    estimatedReading:"Geschätzt",
    extrapolated:"Hochgerechnet",
    unknown:"Unbekannt",
    clear:"Rechnung leeren",
    sectionsNote:"Je Zähler bzw. Abrechnungsabschnitt einen eigenen Abschnitt verwenden. Eingaben werden nicht gespeichert.",
    calculated:"Berechnete Rechnungsreferenzen",
    source:"Referenzquelle",
    formula:"Energie nach Formel",
    readingDelta:"Zählerstandsdifferenz",
    sectionCoverage:"Abschnittsabdeckung (Tage)",
    reported:"Laut Beleg",
    derived:"Aus Abschnitten",
    components:"Summe Teilbeträge",
    invoice_formula:"Rechnungsformel",
    reading_delta:"Zählerstände",
    complete:"Vollständig",
    incomplete_measurement:"Unvollständige Messung",
    missing_invoice_value:"Kein Rechnungswert",
    currency_mismatch:"Abweichende Währung",
    incomplete:"Unvollständig",
    no_elapsed:"Keine verstrichene Zeit",
    coverage:"Datenabdeckung",
    ledger:"Recorder-Historie",
    work_price:"Arbeitskosten",
    billing_work:"Abrechnungs-Arbeitskosten",
    billing_base:"Grundkosten",
    price_schedule:"Arbeitspreishistorie",
    terms_schedule:"Abrechnungsbedingungen",
    duration:"Dauer (h)",
    count:"Intervalle",
    events:"Negative Zählersprünge",
    sample:"Messzeitpunkt (UTC)",
    delta:"Differenz (m³)",
    details:"Details",
    limited:"Details begrenzt – Zeitraum verkleinern. Anzahl vollständig.",
    qualityNote:"Kategorien können sich überschneiden. Keine automatische Korrektur. Intervalle in der Zeitzone des Dienstes; Messzeitpunkte in UTC.",
    uncovered:"Fehlende Recorder-Abdeckung",
    gap:"Interpolierte Recorder-Lücke",
    negative:"Negativer Zählersprung",
    invalid_volume:"Ungültiges Volumen",
    missing_factor:"Fehlender Brennwert",
    invalid_energy:"Ungültige Energie",
    boundary_interpolation:"Interpolierte Zeitgrenze",
    month_boundary_estimate:"Geschätzter Monatswechsel",
    unpriced:"Fehlender Arbeitspreis",
    missing_billing_terms:"Fehlende Abrechnungsbedingungen",
    noIssues:"Keine Auffälligkeiten in diesem Zeitraum.",
    errors:"Berechnung fehlgeschlagen. Daten, Eingaben und Dienst prüfen und erneut versuchen.",
    analysis_busy:"Analyse ausgelastet; bitte erneut versuchen.",
    analysis_unavailable:"Analyse nicht verfügbar; Integration aktualisieren.",
    invalid_date_range:"Datumsbereich ungültig oder zu viele Diagrammpunkte; kürzeren Zeitraum oder gröbere Auflösung wählen.",
    invalid_invoice:"Rechnungsfelder und überschneidungsfreie Abschnitte prüfen.",
    not_found:"Dienst nicht verfügbar oder nicht lesbar.",
    invalid_format:"Ungültige Eingabe.",
    yearToDate:"Dieses Jahr",
    monthToDate:"Dieser Monat",
    lastYear:"Letztes Jahr",
    historical:"Verfügbar seit",
    noValues:"Keine nutzbaren Werte im Zeitraum.",
    section:"Abschnitt",
    invoiceGap:"Abschnitte decken die Rechnung nicht vollständig ab; eingegebene Gesamtwerte bleiben unabhängig.",
    mismatch:"Rechnungswährung weicht ab; keine monetäre Abweichungsberechnung.",
    billedFormulaDiff:"Beleg minus berechnete Energie (kWh)",
    sumDiff:"Beleg minus Abschnittssummen",
    elapsed:"Verstrichene Stunden",
    basis:"Preisbasis",
    update:"Aktualisieren",
    comparison:"Vergleich",
    timeZone:"Zeitzone",
    noResult:"Berechnen, um Ergebnisse zu sehen.",
    truncation:"Gekürzt",
    selected:"Gewählter Dienst",
    resetNote:"Ein Dienstwechsel leert Rechnungseingaben und bisherige Ergebnisse.",
    invalidNumber:"Positive Dezimalzahlen oder Null ohne Tausendertrennzeichen (max. 9 Vor- und 6 Nachkommastellen).",
    estimateLegend:"≈ geschätzt · † bekannter Teilbetrag · — nicht verfügbar",
    netTotal:"Gesamt netto",
    grossTotal:"Gesamt brutto",
    costBasis:"Preisbasis",
    download:"Export",
    qualityMissing:"Fehlend",
    formulaNote:"Belegwerte und berechnete Referenzen werden getrennt angezeigt.",
    invoiceDate:"Abrechnungszeitraum",
    applyDates:"Gewählten Zeitraum übernehmen",
    days:"Tage",
    rawDelta:"Gesamtdifferenz der Quellstatistik; kein physischer Zählerstand.",
    invoiceInput:"Rechnungsdaten",
    returned:"Berechnet am",
    noChart:"Keine darstellbaren Werte.",
  },
};
const CSS = `
:host {
  display:block;
  color:var(--primary-text-color,#20252a);
  font-family:var(--paper-font-body1_-_font-family,Roboto,Arial,sans-serif);
  --gcv-accent:var(--primary-color,#039be5);
  --gcv-line:var(--divider-color,#dce1e5);
  --gcv-muted:var(--secondary-text-color,#626b73);
  --gcv-bg:var(--card-background-color,#fff);
  --gcv-soft:var(--secondary-background-color,#f3f5f7);
  --gcv-ref:#8a93a6
}
* {
  box-sizing:border-box
}
ha-card {
  display:block;
  background:var(--gcv-bg);
  border-radius:var(--ha-card-border-radius,14px);
  border:1px solid var(--gcv-line);
  overflow:hidden
}
.shell {
  padding:clamp(12px,2.4vw,27px);
  max-width:1450px;
  margin:auto
}
h1 {
  font-size:clamp(22px,3vw,30px);
  letter-spacing:-.02em;
  margin:0
}
h2 {
  font-size:19px;
  margin:0 0 12px
}
h3 {
  font-size:16px;
  margin:0 0 10px
}
p {
  margin:8px 0;
  line-height:1.5
}
.muted {
  color:var(--gcv-muted);
  font-size:13px
}
.top,.row,.tabs,.actions {
  display:flex;
  align-items:center;
  gap:10px;
  flex-wrap:wrap
}
.top {
  justify-content:space-between;
  margin-bottom:18px
}
.tabs {
  gap:4px;
  padding:4px;
  border:1px solid var(--gcv-line);
  border-radius:12px;
  background:var(--gcv-soft);
  margin:18px 0
}
.tabs button {
  flex:1;
  min-width:110px;
  white-space:normal
}
.tabs button[aria-pressed=true] {
  background:var(--gcv-bg);
  color:var(--gcv-accent);
  box-shadow:0 1px 5px #0001
}
.tabs button:not([aria-pressed=true]) {
  border-color:transparent;
  background:transparent
}
.section {
  border:1px solid var(--gcv-line);
  border-radius:12px;
  padding:16px;
  margin:14px 0;
  min-width:0
}
.fields {
  display:grid;
  grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));
  gap:10px;
  align-items:end
}
label {
  display:flex;
  flex-direction:column;
  gap:5px;
  font-weight:500;
  font-size:13px;
  color:var(--gcv-muted);
  min-width:0
}
label.check {
  flex-direction:row;
  align-items:center;
  padding:8px 0
}
input,select,button {
  font:inherit;
  color:inherit
}
input:not([type=checkbox]),select {
  background:var(--gcv-soft);
  border:1px solid var(--gcv-line);
  border-radius:8px;
  padding:10px;
  min-height:42px;
  width:100%;
  min-width:0
}
button {
  border:1px solid var(--gcv-line);
  border-radius:9px;
  padding:10px 15px;
  background:var(--gcv-bg);
  cursor:pointer;
  font-weight:600;
  min-height:42px
}
button.primary {
  background:var(--gcv-accent);
  color:var(--text-primary-color,#fff);
  border-color:var(--gcv-accent)
}
button:disabled {
  opacity:.5;
  cursor:default
}
button:focus-visible,input:focus-visible,select:focus-visible {
  outline:2px solid var(--gcv-accent);
  outline-offset:2px
}
.actions {
  margin-top:12px
}
.cards {
  display:grid;
  grid-template-columns:repeat(auto-fit,minmax(min(185px,100%),1fr));
  gap:12px
}
.tile {
  border:1px solid var(--gcv-line);
  border-radius:12px;
  padding:15px;
  min-width:0
}
.tile .value {
  font-size:clamp(21px,2.8vw,30px);
  font-weight:600;
  font-variant-numeric:tabular-nums;
  overflow-wrap:anywhere;
  line-height:1.25;
  margin:6px 0
}
.tile.accent {
  border-color:var(--gcv-accent)
}
.notice {
  background:var(--gcv-soft);
  border-left:4px solid var(--gcv-accent);
  padding:11px 14px;
  border-radius:6px;
  margin:12px 0;
  font-size:14px;
  line-height:1.5
}
.warn {
  border-left-color:var(--warning-color,#e4a300)
}
.error {
  border-left-color:var(--error-color,#c53939)
}
.scroll {
  overflow-x:auto;
  max-width:100%
}
table {
  border-collapse:collapse;
  width:100%;
  font-size:13px;
  font-variant-numeric:tabular-nums
}
th,td {
  text-align:left;
  padding:9px 10px;
  border-bottom:1px solid var(--gcv-line);
  vertical-align:top;
  white-space:nowrap
}
th {
  color:var(--gcv-muted);
  font-weight:600
}
tbody tr:last-child td {
  border-bottom:0
}
td.wrap {
  white-space:normal
}
details {
  margin-top:12px
}
summary {
  cursor:pointer;
  color:var(--gcv-accent);
  font-weight:600;
  padding:6px 0
}
.chart-layout {
  display:grid;
  grid-template-columns:max-content minmax(0,1fr);
  column-gap:6px;
  min-width:0;
  padding-top:10px
}
.chart-axis {
  position:relative;
  height:170px;
  min-width:44px;
  font-size:11px;
  color:var(--gcv-muted);
  text-align:right;
  padding-right:6px;
  border-right:1px solid var(--gcv-line)
}
.axis-tick {
  position:absolute;
  right:6px;
  transform:translateY(-50%);
  white-space:nowrap
}
.axis-unit {
  text-align:left;
  font-size:12px;
  color:var(--gcv-muted);
  margin:8px 0 0
}
.chart {
  display:flex;
  align-items:stretch;
  gap:0;
  min-width:0;
  overflow-x:auto;
  padding-bottom:6px
}
.col {
  min-width:38px;
  flex:1;
  display:flex;
  flex-direction:column;
  align-items:center;
  justify-content:flex-start;
  gap:5px;
  font-size:10px;
  color:var(--gcv-muted)
}
.track {
  height:170px;
  flex-shrink:0;
  width:100%;
  display:flex;
  align-items:flex-end;
  justify-content:center;
  border-bottom:1px solid var(--gcv-line);
  background:repeating-linear-gradient(to bottom,var(--gcv-line) 0 1px,transparent 1px 25%)
}
.bar {
  width:75%;
  max-width:42px;
  border-radius:4px 4px 0 0;
  background:var(--gcv-accent);
  min-height:0
}
.bar.ref {
  background:var(--gcv-ref)
}
.bar.estimated {
  background:repeating-linear-gradient(45deg,var(--gcv-accent),var(--gcv-accent) 4px,transparent 4px,transparent 7px);
  border:1px solid var(--gcv-accent)
}
.bar.ref.estimated {
  background:repeating-linear-gradient(45deg,var(--gcv-ref),var(--gcv-ref) 4px,transparent 4px,transparent 7px);
  border-color:var(--gcv-ref)
}
.bar.partial {
  opacity:.55;
  border:1px dashed currentColor
}
.bar.missing {
  height:0!important;
  min-height:0;
  background:none;
  border:0
}
.meter {
  height:7px;
  background:var(--gcv-soft);
  border-radius:6px;
  overflow:hidden;
  min-width:90px
}
.fill {
  height:100%;
  background:var(--gcv-accent)
}
.split {
  display:grid;
  grid-template-columns:repeat(auto-fit,minmax(min(330px,100%),1fr));
  gap:12px
}
.num {
  text-align:right
}
.footer {
  margin-top:14px
}
.sectionHead {
  display:flex;
  justify-content:space-between;
  align-items:center;
  gap:10px;
  flex-wrap:wrap
}
.badge {
  display:inline-block;
  background:var(--gcv-soft);
  padding:4px 8px;
  border-radius:7px;
  font-size:12px;
  font-weight:600
}
@media(max-width:500px) {
  .shell {
  padding:12px
}
.section {
  padding:12px
}
.tabs button {
  min-width:90px;
  padding:8px;
  font-size:12px
}
.tile {
  padding:12px
}
.top {
  align-items:flex-start
}

}
`;
const validNumber = v => /^[0-9]{1,9}([.,][0-9]{1,6})?$/.test(v);
const present = v => v !== null && v !== undefined && typeof v === "number" && Number.isFinite(v);
export function dateInZone(timeZone, now = new Date()) {
  const parts = new Intl.DateTimeFormat("en-CA",{
    year:"numeric",
    month:"2-digit",
    day:"2-digit",
    timeZone
  }).formatToParts(now);
  return ["year","month","day"].map(k=>parts.find(p=>p.type===k).value).join("-");
}
export function validateRange(a,b,today) {
  const valid = d => /^\d{4}-\d{2}-\d{2}$/.test(d) && Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10) === d;
  return valid(a) && valid(b) && a <= b && b <= today && (Date.parse(b)-Date.parse(a))/86400000 < 1830;
}
// Calendar arithmetic is independent of browser timezone and DST.
export function nextInvoiceSection(draft) {
  const previous=draft.sections.at(-1);
  if(!previous)return {from:draft.from,to:draft.to,reading_type:"unknown"};
  let from="",to="";
  if(validateRange(draft.from,previous.to,draft.to)&&previous.to<draft.to){
    from=new Date(Date.parse(previous.to)+86400000).toISOString().slice(0,10);
    to=draft.to;
  }
  return {from,to,reading_type:"unknown"};
}

// Four evenly spaced nonnegative ticks, with a rounded upper bound.
export function chartScale(maximum) {
  const target=present(maximum)&&maximum>0?maximum/4:0.25;
  const magnitude=10**Math.floor(Math.log10(target));
  const step=[1,2,2.5,5,10].find(n=>n*magnitude>=target)*magnitude;
  const max=step*4;
  return {max,ticks:Array.from({length:5},(_,i)=>(4-i)*step)};
}

export function serviceLabels(entries,lang,fallback) {
  const captions=entries.map(e=>{
    const provider=e.provider_name==="Manual"&&lang==="de"?"Manuell":e.provider_name;
    const title=e.title||fallback;
    return provider&&provider!==title?`${title} · ${provider}`:title;
  });
  return captions.map((label,i)=>{
    const matches=captions.filter(c=>c===label);
    const ordinal=captions.slice(0,i+1).filter(c=>c===label).length;
    return matches.length>1?`${label} (${ordinal})`:label;
  });
}
export function buildInvoice(draft) {
  const amounts = {},
  sections = [];
  const optional = (src,keys) => Object.fromEntries(keys.filter(k=>String(src[k]??"").trim()!=="").map(k=>{
    const v=String(src[k]).trim();
    if(!validNumber(v))throw new Error("invalidNumber");
    return [k,v];
  }));
  for(const basis of ["net","gross"]){
    const values=optional(draft[basis]||{},["work","base","total"]);
    if(Object.keys(values).length)amounts[basis]=values;
  }
  for(const row of draft.sections){
    sections.push({
      from:row.from,
      to:row.to,
      reading_type:row.reading_type,
      ...optional(row,["m3","kwh","meter_start","meter_end","calorific_value","correction_factor"])
    });
  }
  const payload = {
    from:draft.from,
    to:draft.to,
    ...optional(draft,["m3","kwh"]),
    sections
  };
  if(Object.keys(amounts).length){
    const currency=String(draft.currency||"").trim().toUpperCase();
    if(!/^[A-Z]{3}$/.test(currency))throw new Error("invalid_invoice");
    payload.amounts={
      currency,
      ...amounts
    };
  }
  return payload;
}
export function metricValue(b,metric){
  const p=b.period;
  if(metric==="m3"||metric==="kwh") return {
    strict:p[metric],
    known:p[`known_${metric}`],
    estimated:metric==="m3"?p.volume_estimated:p.estimated
  };
  return {
    strict:b[metric]?.total,
    known:b[metric]?.known_total,
    estimated:b.estimated
  };
}
export function csvText(rows){
  return "\ufeff"+rows.map(row=>row.map(v=>{
    let s=v==null?"":String(v);
    if(typeof v==="string"&&/^[\s]*[=+\-@\t\r]/.test(s))s="'"+s;
    return '"'+s.replaceAll('"','""')+'"';
  }).join(";")).join("\r\n")+"\r\n";
}
export function exportRows(tab,payload){
  const metadata=[['calculated_at',payload.calculated_at],['stale',payload.stale],['timezone',payload.timezone],['currency',payload.cost_currency]];
  if(tab==="overview"){
    const rows=[['series','from','to','m3','known_m3','kwh','known_kwh','raw_work_cost','known_raw_work_cost','net_work','net_base','net_total','known_net_total','gross_work','gross_base','gross_total','known_gross_total','vat_total','known_vat_total','expected_seconds','volume_seconds','energy_seconds','cost_seconds','ongoing','volume_estimated','estimated','cost_estimated','partial','flags']];
    for(const key of ['primary','reference'])for(const b of (payload.series[key] ? [payload.series[key].summary,...payload.series[key].points] : [])){
      const p=b.period;
      rows.push([b===payload.series[key].summary?`${key}_summary`:key,p.from,p.to,p.m3,p.known_m3,p.kwh,p.known_kwh,p.cost,p.known_cost,b.net.work,b.net.base,b.net.total,b.net.known_total,b.gross.work,b.gross.base,b.gross.total,b.gross.known_total,b.vat.total,b.vat.known_total,p.expected_seconds,p.volume_seconds,p.energy_seconds,p.cost_seconds,p.ongoing,p.volume_estimated,p.estimated,p.cost_estimated,b.partial,p.flags.join('|')]);
    }
    if(payload.series.comparison){
      const c=payload.series.comparison;
      rows.push([],['equal_calendar_days',c.equal_calendar_days,'equal_elapsed_seconds',c.equal_elapsed_seconds,'complete_calendar_periods',c.complete_calendar_periods],['metric','difference','percent','estimated']);
      for(const metric of ['m3','kwh','net_total','gross_total'])rows.push([metric,c[metric].difference,c[metric].percent,c[metric].estimated]);
    }
    return [...metadata,[],...rows];
  }
  if(tab==="invoice"){
    const c=payload.comparison,
    rows=[['scope','from','to','metric','invoice','source','measured','known_measured','difference','difference_percent','status']];
    const add=(scope,a,b,m,v)=>{
      if(v)rows.push([scope,a,b,m,v.invoice,v.invoice_source,v.measured,v.known_measured,v.difference,v.difference_percent,v.status]);
    };
    for(const m of ['m3','kwh'])add('total',c.from,c.to,m,c[m]);
    for(const basis of ['net','gross'])for(const key of ['work','base','total'])add('total',c.from,c.to,`${basis}_${key}`,c.amount_comparison?.[basis]?.[key]);
    for(const [i,s] of c.sections.entries())for(const m of ['m3','kwh'])add(`section_${i+1}`,s.from,s.to,m,s[m]);
    return [...metadata,[],...rows];
  }
  const q=payload.quality,
  rows=[['from',q.period?.from,'to',q.period?.to,'measurement_status',q.measurement_status],['coverage','seconds','missing_seconds','percent']];
  for(const [key,v] of Object.entries(q.coverage))rows.push([key,v.seconds,v.missing_seconds,v.percent]);
  rows.push([],['issue','seconds','interval_count','truncated','start_ts','end_ts']);
  for(const [key,v] of Object.entries(q.issues)){
    rows.push([key,v.seconds,v.interval_count,v.truncated]);
    for(const i of v.intervals)rows.push([key,null,null,null,i.start_ts,i.end_ts]);
  }
  rows.push([],['negative_count',q.negative_transitions.count,'truncated',q.negative_transitions.truncated],['previous_sample_ts','sample_ts','delta_m3','affected_start_ts','affected_end_ts']);
  for(const e of q.negative_transitions.events)rows.push([e.previous_sample_ts,e.sample_ts,e.delta_m3,e.affected_start_ts,e.affected_end_ts]);
  return [...metadata,[],...rows];
}
function el(tag, props={}, ...children){
  const n=document.createElement(tag);
  for(const [k,v] of Object.entries(props)){
    if(v==null)continue;
    if(k==="class")n.className=v;
    else if(k==="text")n.textContent=v;
    else if(k.startsWith("on"))n.addEventListener(k.slice(2),v);
    else if(k==="checked"||k==="disabled"||k==="value")n[k]=v;
    else n.setAttribute(k,String(v));
  }
  for(const c of children.flat(Infinity))if(c!=null)n.append(c instanceof Node?c:document.createTextNode(String(c)));
  return n;
}
const button=(text,action,cls="",disabled=false)=>el("button",{
  type:"button",
  class:cls,
  disabled,
  onclick:action
},text);
const field=(label,control)=>el("label",{},label,control);
const option=(value,text)=>el("option",{
  value
},text);
const section=(title,...body)=>el("section",{
  class:"section"
},el("h2",{},title),...body);
const note=(text,cls="")=>el("div",{
  class:`notice ${cls}`,
  role:"status"
},text);
const table=(headers,rows)=>el("div",{
  class:"scroll"
},el("table",{},el("thead",{},el("tr",{},headers.map(h=>el("th",{
  scope:"col"
},h)))),el("tbody",{},rows.map(r=>el("tr",{},r.map(c=>el("td",{},c??"—")))))));
const blankDraft=(from,to,currency="")=>({
  from,
  to,
  currency,
  m3:"",
  kwh:"",
  net:{},
  gross:{},
  sections:[]
});
const BaseElement=globalThis.HTMLElement||class {};
export class GasCalorificAnalysisCard extends BaseElement {
  constructor(){
    super();
    this.attachShadow({
      mode:"open"
    });
    this.tab="overview";
    this.entries=[];
    this.entryId="";
    this.params={
      from:"",
      to:"",
      interval:"month",
      compare:false,
      refFrom:"",
      refTo:""
    };
    this.draft=blankDraft("","");
    this.results={};
    this.metric="kwh";
        this.token=0;
    this.loading=false;
    this.listLoading=false;
    this.error="";
    this.started=false;
  }
  setConfig(config){
    this.config={
      ...config
    };
    if(this.isConnected&&this._hass&&!this.started)this.loadEntries();
  }
  getCardSize(){
    return 18;
  }
  getGridOptions(){
    return {
      columns:12,
      rows:"auto",
      min_columns:6,
      min_rows:3
    };
  }
  static getStubConfig(){
    return {
      type:"custom:gas-calorific-analysis-card"
    };
  }
  get lang(){
    return (this._hass?.language||this._hass?.locale?.language||"en").toLowerCase().startsWith("de")?"de":"en";
  }
  t(key){
    return TEXT[this.lang][key]??key;
  }
  get entry(){
    return this.entries.find(e=>e.entry_id===this.entryId);
  }
  get zone(){
    return this.entry?.timezone||this._hass?.config?.time_zone||"UTC";
  }
  get today(){
    try{
      return dateInZone(this.zone);
    }catch{
      return dateInZone("UTC");
    }
  }
  set hass(value){
    const old=this._hass,
    previousLang=this.lang;
    this._hass=value;
    if(old&&(old.connection!==value.connection||old.user?.id!==value.user?.id)){
      this.token++;
      this.started=false;
      this.entries=[];
      this.entryId="";
      this.results={};
      this.draft=blankDraft("","");
      this.loading=false;
      this.listLoading=false;
      this.error="";
    }
    if(this.isConnected){
      if(!this.started)this.loadEntries();
      else if(previousLang!==this.lang)this.render();
    }
  }
  connectedCallback(){
    this.render();
    if(this._hass&&!this.started)this.loadEntries();
  }
  disconnectedCallback(){
    this.token++;
    this.loading=false;
    this.listLoading=false;
    this.started=false;
    this.results={};
    this.entries=[];
    this.entryId="";
    this.draft=blankDraft("","");
  }
  number(value,unit="",digits=2){
    if(!present(value))return "—";
    return new Intl.NumberFormat(this.lang,{
      maximumFractionDigits:digits,
      minimumFractionDigits:digits
    }).format(value)+(unit?` ${unit}`:"");
  }
  display(strict,known,estimated,unit=""){
    const v=present(strict)?strict:known;
    return present(v)?`${estimated?"≈ ":""}${this.number(v,unit)}${!present(strict)?" †":""}`:"—";
  }
  isoLabel(date){
    if(!date)return "—";
    return new Intl.DateTimeFormat(this.lang,{
      dateStyle:"medium",
      timeZone:"UTC"
    }).format(new Date(`${date}T00:00:00Z`));
  }
  rangeLabel(p){
    return `${this.isoLabel(p.from)} – ${this.isoLabel(p.to)}`;
  }
  stamp(ts,zone=this.zone){
    return present(ts)?new Intl.DateTimeFormat(this.lang,{
      timeZone:zone,
      dateStyle:"short",
      timeStyle:"short"
    }).format(new Date(ts*1000)):"—";
  }
  unit(metric,data){
    return metric==="m3"?"m³":metric==="kwh"?"kWh":data?.cost_currency||"";
  }
  async loadEntries(){
    if(!this._hass||this.listLoading)return;
    this.started=true;
    this.listLoading=true;
    this.loading=false;
    this.error="";
    this.results={};
    const token=++this.token;
    this.render();
    try{
      const r=await this._hass.callWS({
        type:NS+"entries"
      });
      if(token!==this.token||!this.isConnected)return;
      this.entries=Array.isArray(r.entries)?r.entries:[];
      const wanted=this.entries.find(e=>e.entry_id===this.entryId)||this.entries.find(e=>e.entry_id===this.config?.entry_id)||this.entries.find(e=>e.available)||this.entries[0];
      if(wanted?.entry_id!==this.entryId)this.selectEntry(wanted?.entry_id||"");
    }catch(e){
      if(token!==this.token)return;
      this.entries=[];
      this.entryId="";
      this.draft=blankDraft("","");
      this.error=Object.hasOwn(TEXT.en,e?.code)?this.t(e.code):this.t("errors");
    }finally{
      if(token===this.token){
        this.listLoading=false;
        this.render();
      }
    }
  }
  selectEntry(id){
    this.entryId=id;
    this.results={};
    this.loading=false;
    this.error="";
    const today=this.today,
    year=Number(today.slice(0,4));
    this.params={
      from:`${year}-01-01`,
      to:today,
      interval:"month",
      compare:false,
      refFrom:`${year-1}-01-01`,
      refTo:`${year-1}-12-31`
    };
    this.draft=blankDraft(this.params.from,this.params.to,this.entry?.cost_currency||"");
  }
  invalidate(target=this.tab){
    this.token++;
    this.loading=false;
    this.error="";
    if(target==="invoice")delete this.results.invoice;
    else{
      delete this.results.overview;
      delete this.results.quality;
    }
    this.renderResult();
  }
  changeTab(tab){
    if(this.tab===tab)return;
    this.token++;
    this.loading=false;
    this.error="";
    this.tab=tab;
    this.render();
  }
  preset(key){
    const today=this.today,
    y=Number(today.slice(0,4));
    if(key==="yearToDate"){
      this.params.from=`${y}-01-01`;
      this.params.to=today;
      this.params.interval="month";
    }else if(key==="monthToDate"){
      this.params.from=today.slice(0,7)+"-01";
      this.params.to=today;
      this.params.interval="day";
    }else{
      this.params.from=`${y-1}-01-01`;
      this.params.to=`${y-1}-12-31`;
      this.params.interval="month";
    }
    this.invalidate();
    this.render();
  }
  input(label,obj,key,{
    type="text",
    disabled=false,
    change=null
  }={}){
    const control=el("input",{
      type,
      value:obj[key]??"",
      max:type==="date"?this.today:null,
      inputmode:type==="text"?(key==="currency"?"text":"decimal"):null,
      disabled,
      oninput:e=>{
        obj[key]=e.target.value;
        this.invalidate();
        if(change)change();
      }
    });
    return field(label,control);
  }
  select(label,value,choices,onchange,disabled=false){
    const control=el("select",{
      // An explicit accessible name prevents option text from becoming part
      // of the wrapping label, particularly after a locale switch.
      "aria-label":label,
      disabled,
      onchange:e=>onchange(e.target.value)
    },choices.map(([v,t])=>option(v,t)));
    control.value=value;
    return field(label,control);
  }
  async calculate(){
    if(this.loading||this.listLoading||!this.entry?.available)return;
    const tab=this.tab,
    params={
      ...this.params
    },
    token=++this.token;
    let msg={
      entry_id:this.entryId
    };
    this.error="";
    delete this.results[tab];
    try{
      if(tab==="invoice"){
        const invoice=buildInvoice(this.draft);
        if(!validateRange(invoice.from,invoice.to,this.today))throw new Error("invalid_date_range");
        msg={
          ...msg,
          type:NS+"invoice",
          invoice
        };
      }else{
        if(!validateRange(params.from,params.to,this.today))throw new Error("invalid_date_range");
        msg={
          ...msg,
          type:NS+(tab==="overview"?"series":"quality"),
          from:params.from,
          to:params.to
        };
        if(tab==="overview"){
          msg.interval=params.interval;
          if(params.compare){
            if(!validateRange(params.refFrom,params.refTo,this.today))throw new Error("invalid_date_range");
            msg.comparison={
              from:params.refFrom,
              to:params.refTo
            };
          }
        }
      }
    }catch(e){
      this.error=Object.hasOwn(TEXT.en,e?.message)?this.t(e.message):this.t("errors");
      this.renderResult();
      return;
    }
    this.loading=true;
    this.renderResult();
    try{
      const response=await this._hass.callWS(msg);
      if(token!==this.token||!this.isConnected)return;
      this.results[tab]=response;
    }catch(e){
      if(token!==this.token)return;
      this.error=Object.hasOwn(TEXT.en,e?.code)?this.t(e.code):this.t("errors");
    }finally{
      if(token===this.token){
        this.loading=false;
        this.renderResult();
      }
    }
  }
  render(){
    const root=this.shadowRoot;
    if(!root)return;
    root.replaceChildren(el("style",{
      text:CSS
    }));
    const card=el("ha-card",{},el("div",{
      class:"shell"
    }));
    const body=card.firstChild;
    root.append(card);
    body.append(el("div",{
      class:"top"
    },el("h1",{},this.config?.title||this.t("title")),button(this.t("refresh"),()=>this.loadEntries(),"",this.listLoading)));
    if(this.listLoading){
      body.append(note(this.t("loading")));
      return;
    }
    if(!this.entries.length){
      body.append(note(this.error||this.t("empty")));
      return;
    }
    const labels=serviceLabels(this.entries,this.lang,this.t("service"));
    body.append(this.select(this.t("service"),this.entryId,this.entries.map((e,i)=>[e.entry_id,`${labels[i]}${e.available?"":" — "+this.t("unavailable")}`]),v=>{
      this.token++;
      this.selectEntry(v);
      this.render();
    }));
    body.append(el("p",{
      class:"muted"
    },`${this.t("timeZone")}: ${this.zone}${present(this.entry?.available_from_ts)?" · "+this.t("historical")+" "+this.stamp(this.entry.available_from_ts):""}`));
    if(this.entry?.stale&&!this.results[this.tab])body.append(note(this.t("stale"),"warn"));
    if(!this.entry?.available){
      body.append(note(this.t("unavailable")));
      return;
    }
    body.append(el("nav",{
      class:"tabs",
      "aria-label":this.t("title")
    },["overview","invoice","quality"].map(key=>el("button",{
      type:"button",
      "aria-pressed":String(this.tab===key),
      onclick:()=>this.changeTab(key)
    },this.t(key)))));
    body.append(this.tab==="invoice"?this.invoiceForm():this.periodForm());
    this.resultArea=el("div",{
      "aria-live":"off"
    });
    body.append(this.resultArea);
    this.renderResult();
  }
  periodForm(){
    const p=this.params;
    const fields=el("div",{
      class:"fields"
    },this.input(this.t("from"),p,"from",{
      type:"date"
    }),this.input(this.t("to"),p,"to",{
      type:"date"
    }));
    if(this.tab==="overview")fields.append(this.select(this.t("interval"),p.interval,["day","week","month","year"].map(k=>[k,this.t(k)]),v=>{
      p.interval=v;
      this.invalidate();
    }));
    const content=section(this.t("primary"),el("div",{
      class:"actions"
    },["yearToDate","monthToDate","lastYear"].map(k=>button(this.t(k),()=>this.preset(k)))),fields);
    if(this.tab==="overview"){
      content.append(el("label",{
        class:"check"
      },el("input",{
        type:"checkbox",
        checked:p.compare,
        onchange:e=>{
          p.compare=e.target.checked;
          this.invalidate();
          this.render();
        }
      }),this.t("compare")));
      if(p.compare)content.append(el("div",{
        class:"fields"
      },this.input(this.t("reference")+" · "+this.t("from"),p,"refFrom",{
        type:"date"
      }),this.input(this.t("reference")+" · "+this.t("to"),p,"refTo",{
        type:"date"
      })));
    }
    return content;
  }
  invoiceForm(){
    const d=this.draft,
    body=el("div",{},section(this.t("invoiceDate"),el("div",{
      class:"fields"
    },this.input(this.t("from"),d,"from",{
      type:"date"
    }),this.input(this.t("to"),d,"to",{
      type:"date"
    })),el("div",{
      class:"actions"
    },button(this.t("applyDates"),()=>{
      d.from=this.params.from;
      d.to=this.params.to;
      this.invalidate();
      this.render();
    }),button(this.t("clear"),()=>{
      this.draft=blankDraft(this.params.from,this.params.to,this.entry?.cost_currency||"");
      this.invalidate();
      this.render();
    }))));
    const totals=section(this.t("invoiceTotals"),el("p",{
      class:"muted"
    },this.t("inputNote")),el("p",{class:"muted"},this.t("resetNote")),el("div",{
      class:"fields"
    },this.input(this.t("volume"),d,"m3"),this.input(this.t("energy"),d,"kwh"),this.input(this.t("currency"),d,"currency")));
    for(const basis of ["net","gross"]){
      totals.append(el("h3",{
        style:"margin-top:16px"
      },this.t(basis)),el("div",{
        class:"fields"
      },["work","base","total"].map(k=>this.input(this.t(k),d[basis],k))));
    }
    body.append(totals);
    const sec=section(this.t("sections"),el("p",{
      class:"muted"
    },this.t("sectionsNote")));
    for(const [i,row] of d.sections.entries()){
      const box=el("div",{
        class:"section"
      },el("div",{
        class:"sectionHead"
      },el("h3",{},`${this.t("section")} ${i+1}`),button(this.t("remove"),()=>{
        d.sections.splice(i,1);
        this.invalidate();
        this.render();
      })),el("div",{
        class:"fields"
      },this.input(this.t("from"),row,"from",{
        type:"date"
      }),this.input(this.t("to"),row,"to",{
        type:"date"
      }),this.input(this.t("volume"),row,"m3"),this.input(this.t("energy"),row,"kwh"),this.input(this.t("startMeter"),row,"meter_start"),this.input(this.t("endMeter"),row,"meter_end"),this.input(this.t("calorific"),row,"calorific_value"),this.input(this.t("correction"),row,"correction_factor"),this.select(this.t("reading"),row.reading_type,["unknown","operator","customer","estimated","extrapolated"].map(k=>[k,this.t(k==="estimated"?"estimatedReading":k)]),v=>{
        row.reading_type=v;
        this.invalidate();
      })));
      sec.append(box);
    }
    sec.append(button(this.t("add"),()=>{
      if(d.sections.length<60){
        d.sections.push(nextInvoiceSection(d));
        this.invalidate();
        this.render();
      }
    },"",d.sections.length>=60));
    body.append(sec);
    return body;
  }
  resultMeta(data,period){
    const out=[];
    if(data.stale)out.push(note(this.t("stale"),"warn"));
    if(period?.ongoing)out.push(note(this.t("ongoing")));
    if(data.calculated_at)out.push(el("p",{
      class:"muted"
    },`${this.t("returned")}: ${this.stamp(Date.parse(data.calculated_at)/1000,data.timezone||this.zone)}`));
    return out;
  }
  renderResult(){
    const node=this.resultArea;
    if(!node?.isConnected)return;
    node.replaceChildren(el("div",{
      class:"actions"
    },button(this.loading?this.t("loading"):this.t("load"),()=>this.calculate(),"primary",this.loading||!this.entry?.available)));
    if(this.error){
      node.append(note(this.error,"error"));
      return;
    }
    if(this.loading){
      node.append(note(this.t("loading")));
      return;
    }
    const data=this.results[this.tab];
    if(!data){
      node.append(el("p",{
        class:"muted"
      },this.t("noResult")));
      return;
    }
    if(this.tab==="overview")node.append(this.overviewResult(data));
    else if(this.tab==="invoice")node.append(this.invoiceResult(data));
    else node.append(this.qualityResult(data));
    node.append(el("p",{
      class:"muted"
    },this.t("estimateLegend")),el("div",{
      class:"actions footer"
    },button(this.t("csv"),()=>this.download("csv",data)),button(this.t("json"),()=>this.download("json",data))),el("p",{
      class:"muted"
    },this.t("exportNote")));
  }
  tile(label,value,sub="",accent=false){
    return el("div",{
      class:`tile ${accent?"accent":""}`
    },el("div",{
      class:"muted"
    },label),el("div",{
      class:"value"
    },value),sub?el("div",{
      class:"muted"
    },sub):null);
  }
  metricDisplay(b,key,unit){
    const v=metricValue(b,key);
    return this.display(v.strict,v.known,v.estimated,unit);
  }
  statusLabel(key){
    return this.t(key==="missing"?"missing_factor":key==="sections"?"derived":key);
  }
  overviewResult(data){
    const s=data.series,
    b=s.primary.summary,
    p=b.period,
    unit=data.cost_currency||"",
    content=el("div",{},...this.resultMeta(data,p),el("div",{
      class:"cards"
    },this.tile(this.t("volume"),this.metricDisplay(b,"m3","m³"),this.rangeLabel(p)),this.tile(this.t("energy"),this.metricDisplay(b,"kwh","kWh")),this.tile(this.t("grossTotal"),this.metricDisplay(b,"gross",unit),"",true)));
    if(!b.billing_terms_configured)content.append(note(this.t("terms"),"warn"));
    if(!p.tariffs_configured)content.append(note(this.t("noPrice"),"warn"));
    const costs=section(this.t("costs"),table(["",this.t("net"),this.t("vat"),this.t("gross")],["work","base","total"].map(k=>[this.t(k),...["net","vat","gross"].map(base=>this.display(b[base][k],b[base][`known_${k}`],k!=="base"&&b.estimated,unit))])),el("p",{
      class:"muted"
    },`${this.t("raw")}: ${this.display(p.cost,p.known_cost,p.cost_estimated,unit)}`),el("p",{
      class:"muted"
    },this.t("warning")));
    content.append(costs);
    if(s.reference){
      const r=s.reference.summary,
      c=s.comparison;
      content.append(section(this.t("comparison"),table(["",this.rangeLabel(p),this.rangeLabel(r.period),this.t("difference"),this.t("percent")],[["m3","volume","m3"],["kwh","energy","kwh"],["net","netTotal","net_total"],["gross","grossTotal","gross_total"]].map(([key,label,cmp])=>[this.t(label),this.metricDisplay(b,key,this.unit(key,data)),this.metricDisplay(r,key,this.unit(key,data)),this.display(c[cmp].difference,null,c[cmp].estimated,this.unit(key,data)),this.display(c[cmp].percent,null,c[cmp].estimated,"%") ])),el("p",{
        class:"muted"
      },this.t(c.equal_calendar_days&&c.complete_calendar_periods?"equal":"unequal"))));
    }
    const chart=section(this.t("chart"),this.select(this.t("metric"),this.metric,[["m3",this.t("volume")],["kwh",this.t("energy")],["net",this.t("netTotal")],["gross",this.t("grossTotal")]],v=>{
      this.metric=v;
      this.renderResult();
    }));
    const max=Math.max(0,...[...s.primary.points,...(s.reference?.points||[])].map(b=>{
      const v=metricValue(b,this.metric);
      return v.strict??v.known??0;
    }));
    const scale=chartScale(max);
    chart.append(this.chartBlock(s.primary,this.t("primary"),scale,data,false));
    if(s.reference)chart.append(this.chartBlock(s.reference,this.t("reference"),scale,data,true));
    content.append(chart);
    return content;
  }
  chartBlock(series,title,scale,data,reference){
    const max=scale.max;
    const unit=this.unit(this.metric,data),
    points=series.points;
    const content=el("div",{
      class:"section"
    },el("h3",{},title),el("p",{
      class:"muted"
    },this.rangeLabel(series.summary.period)));
    const plot=el("div",{
      class:"chart",
      tabindex:"0",
      role:"img",
      "aria-label":`${title} · ${this.t(this.metric==="m3"?"volume":this.metric==="kwh"?"energy":this.metric+"Total")}`
    });
    for(const b of points){
      const v=metricValue(b,this.metric),
      value=v.strict??v.known,
      label=this.display(v.strict,v.known,v.estimated,unit),
      caption=b.period.from,
      bar=el("div",{
        class:`bar ${reference?"ref":""} ${v.estimated?"estimated":""} ${!present(v.strict)&&present(v.known)?"partial":""} ${!present(value)?"missing":""}`,
        style:`height:${present(value)&&max>0?Math.max(0,value/max*100):0}%`,
        title:`${this.rangeLabel(b.period)}: ${label}`
      });
      plot.append(el("div",{
        class:"col"
      },el("div",{
        class:"track"
      },bar),el("span",{
        title:caption
      },this.params.interval==="year"?caption.slice(0,4):caption.slice(5)),el("span",{},present(value)?this.number(value,"",this.metric==="m3"?1:0):"—")));
    }
    if(!points.some(b=>{
      const v=metricValue(b,this.metric);
      return present(v.strict)||present(v.known);
    }))content.append(note(this.t("noChart")));
    const formatter=new Intl.NumberFormat(this.lang,{maximumFractionDigits:8});
    const axis=el("div",{class:"chart-axis","aria-hidden":"true"},
      el("span",{style:"visibility:hidden"},formatter.format(max)),
      scale.ticks.map((tick,i)=>el("span",{class:"axis-tick",style:`top:${i*25}%`},formatter.format(tick)))
    );
    content.append(el("p",{class:"axis-unit"},unit),el("div",{class:"chart-layout"},axis,plot),el("details",{},el("summary",{},this.t("details")),table([this.t("date"),this.t("volume"),this.t("energy"),this.t("netTotal"),this.t("grossTotal")],points.map(b=>[this.rangeLabel(b.period),this.metricDisplay(b,"m3","m³"),this.metricDisplay(b,"kwh","kWh"),this.metricDisplay(b,"net",data.cost_currency||""),this.metricDisplay(b,"gross",data.cost_currency||"")]))));
    return content;
  }
  invoiceResult(data){
    const c=data.comparison,
    unit=data.cost_currency||"",
    billUnit=c.amount_comparison?.invoice_currency||unit,
    rows=[];
    const compare=(label,v,u,iu=u)=>[label,this.number(v.invoice,iu),v.invoice_source?this.statusLabel(v.invoice_source):"—",this.display(v.measured,v.known_measured,v.estimated||v.status==="estimated",u),this.number(v.difference,u),this.number(v.difference_percent,"%"),this.statusLabel(v.status)];
    for(const k of ["m3","kwh"])rows.push(compare(this.t(k==="m3"?"volume":"energy"),c[k],k==="m3"?"m³":"kWh"));
    if(c.amount_comparison)for(const basis of ["net","gross"])for(const k of ["work","base","total"])rows.push(compare(`${this.t(basis)} · ${this.t(k)}`,c.amount_comparison[basis][k],unit,billUnit));
    const heads=["",this.t("bill"),this.t("source"),this.t("measured"),this.t("difference"),this.t("percent"),this.t("status")],
    content=el("div",{},...this.resultMeta(data,c.period),section(this.t("invoice"),el("p",{
      class:"muted"
    },this.rangeLabel(c)),table(heads,rows),el("p",{
      class:"muted"
    },this.t("warning"))));
    if(c.amount_comparison&&!c.amount_comparison.currency_matches)content.append(note(this.t("mismatch"),"warn"));
    if(!c.billing.billing_terms_configured)content.append(note(this.t("terms"),"warn"));
    const summary=c.invoice;
    content.append(section(this.t("calculated"),table(["",this.t("value")],[[this.t("sectionCoverage"),`${summary.section_days} / ${summary.invoice_days}`],[this.t("volume"),this.display(summary.section_m3,summary.known_section_m3,false,"m³")],[this.t("energy"),this.display(summary.section_kwh,summary.known_section_kwh,summary.estimated_section_count>0,"kWh")],[this.t("formula"),this.display(summary.section_formula_kwh,summary.known_section_formula_kwh,false,"kWh")],[this.t("billedFormulaDiff"),this.number(summary.reported_minus_formula_kwh,"kWh")],[this.t("sumDiff")+" · m³",this.number(summary.reported_minus_sections_m3,"m³")],[this.t("sumDiff")+" · kWh",this.number(summary.reported_minus_sections_kwh,"kWh")]]),!summary.sections_complete?note(this.t("invoiceGap"),"warn"):null));
    for(const [i,s] of c.sections.entries())content.append(section(`${this.t("section")} ${i+1} · ${this.rangeLabel(s)}`,el("p",{
      class:"muted"
    },`${this.t("reading")}: ${this.t(s.invoice.reading_type==="estimated"?"estimatedReading":s.invoice.reading_type)} · ${this.t("readingDelta")}: ${this.number(s.invoice.reading_delta_m3,"m³")} · ${this.t("formula")}: ${this.number(s.invoice.formula_kwh,"kWh")}`),table(heads,[compare(this.t("volume"),s.m3,"m³"),compare(this.t("energy"),s.kwh,"kWh")])));
    return content;
  }
  qualityResult(data){
    const q=data.quality,
    content=el("div",{},...this.resultMeta(data,q.period),el("div",{
      class:"cards"
    },this.tile(this.t("measurementStatus"),this.t(q.measurement_status)),this.tile(this.t("volume"),this.number(q.coverage.volume.percent,"%")),this.tile(this.t("energy"),this.number(q.coverage.energy.percent,"%")),this.tile(this.t("events"),this.number(q.negative_transitions.count,"",0),"",true)));
    content.append(section(this.t("coverage"),table(["",this.t("coverage"),this.t("duration"),this.t("qualityMissing")+" (h)"],Object.entries(q.coverage).map(([k,v])=>[this.t(k),el("div",{},this.number(v.percent,"%"),el("div",{
      class:"meter"
    },el("div",{
      class:"fill",
      style:`width:${v.percent??0}%`
    }))),this.number(v.seconds/3600),this.number(v.missing_seconds/3600)]))));
    const issues=section(this.t("details"),el("p",{
      class:"muted"
    },this.t("qualityNote")));
    const affected=Object.entries(q.issues).filter(([,v])=>v.interval_count>0);
    if(!affected.length)issues.append(el("p",{},this.t("noIssues")));
    for(const [k,v] of affected)issues.append(el("details",{},el("summary",{},`${this.statusLabel(k)} · ${this.number(v.seconds/3600,"h")} · ${v.interval_count} ${this.t(v.interval_count===1?"countSingle":"count")}`),v.truncated?note(this.t("limited"),"warn"):null,table([this.t("from"),this.t("to")],v.intervals.map(i=>[this.stamp(i.start_ts,data.timezone),this.stamp(i.end_ts,data.timezone)]))));
    content.append(issues);
    const events=q.negative_transitions;
    if(events.count)content.append(section(this.t("events"),el("p",{
      class:"muted"
    },this.t("rawDelta")),events.truncated?note(this.t("limited"),"warn"):null,table([this.t("sample"),this.t("delta"),this.t("from"),this.t("to")],events.events.map(e=>[this.stamp(e.sample_ts,"UTC"),this.number(e.delta_m3,"m³",8),this.stamp(e.affected_start_ts,data.timezone),this.stamp(e.affected_end_ts,data.timezone)]))));
    return content;
  }
  download(format,data){
    const {
      entry_id,
      ...safe
    }=data;
    const payload=format==="json"?JSON.stringify({
      schema_version:1,
      ...safe
    },null,2):csvText(exportRows(this.tab,safe));
    const blob=new Blob([payload],{
      type:format==="json"?"application/json":"text/csv;charset=utf-8"
    });
    const url=URL.createObjectURL(blob),
    a=el("a",{
      href:url,
      download:`gcv-${this.tab}-${this.today}.${format}`
    });
    this.shadowRoot.append(a);
    a.click();
    a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
}
if(globalThis.customElements&&!customElements.get("gas-calorific-analysis-card")){
  customElements.define("gas-calorific-analysis-card",GasCalorificAnalysisCard);
  window.customCards=window.customCards||[];
  window.customCards.push({
    type:"gas-calorific-analysis-card",
    name:"Gas Calorific Value – Analysis",
    description:"Consumption, billing, invoice comparison and data quality",
    preview:false
  });
}
