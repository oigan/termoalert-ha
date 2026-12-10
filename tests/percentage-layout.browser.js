/* Browser regression: evaluate after loading the real termoalert-card.js.
 * Call runTermoAlertPercentageLayoutRegression(); no backend or HA credentials.
 * Tests only controlled frontend inputs, not simulated provider responses.
 */
globalThis.runTermoAlertPercentageLayoutRegression = function () {
  const host = document.createElement('ha-percentage-regression-host');
  document.body.append(host);
  const shadow = host.attachShadow({ mode: 'open' });
  const frame = document.createElement('div');
  shadow.append(frame);
  const card = document.createElement('termoalert-card');
  frame.append(card);
  card.setConfig({
    system: { normal: 'sensor.test_normal', deficitare: 'sensor.test_deficit', oprite: 'sensor.test_stopped' },
    locations: [],
    system_position: 'top',
  });
  const rows = [];
  const failures = [];
  for (const font of ['Arial, sans-serif', 'system-ui, sans-serif']) {
    for (const width of [320, 390, 560]) {
      for (const inheritedLineHeight of [16, 20, 24, 32]) {
        for (const percent of [0, 9, 67, 100]) {
          frame.style.cssText = `width:${width}px;font:14px/${inheritedLineHeight}px ${font};--primary-text-color:#222;--secondary-text-color:#666;--card-background-color:#fff;--secondary-background-color:#eee`;
          const state = (value, attributes = {}) => ({ state: String(value), attributes });
          card.hass = {
            states: {
              'sensor.test_normal': state(percent),
              'sensor.test_deficit': state(33.22, { count: 3061, total: 9215, breakdown_apa_calda: 0, breakdown_caldura: 33.05, breakdown_ambele: 0.16 }),
              'sensor.test_stopped': state(13.64, { count: 1257, total: 9215 }),
            },
            callService() {},
          };
          const root = card.shadowRoot;
          const ring = root.querySelector('.ringwrap').getBoundingClientRect();
          const group = root.querySelector('.ringc > div').getBoundingClientRect();
          const value = root.querySelector('.ringc b');
          const label = root.querySelector('.ringc small');
          const labelStyle = getComputedStyle(label);
          const valueRect = value.getBoundingClientRect();
          const valueStyle = getComputedStyle(value);
          const mask = getComputedStyle(root.querySelector('.ring')).webkitMaskImage;
          const opening = Number(mask.match(/([\d.]+)%/)[1]) / 100;
          const innerDiameter = ring.width * opening;
          const row = { font, width, inheritedLineHeight, percent, groupHeight: group.height, labelLineHeight: labelStyle.lineHeight, labelFontSize: labelStyle.fontSize, valueWidth: valueRect.width, innerDiameter };
          rows.push(row);
          if (value.innerText !== `${percent}%`) failures.push({ ...row, reason: 'percentage value changed' });
          if (parseFloat(labelStyle.lineHeight) > parseFloat(labelStyle.fontSize) * 1.2) failures.push({ ...row, reason: 'small label inherits oversized HA line-height' });
          if (group.height > 33) failures.push({ ...row, reason: 'percentage group is taller than the compact donut label area' });
          if (valueRect.width > innerDiameter + 0.5) failures.push({ ...row, reason: 'percentage is wider than the donut opening' });
          for (const [name, box] of [['percentage', valueRect], ['label', label.getBoundingClientRect()]]) {
            const dx = Math.max(Math.abs(box.left - ring.left - ring.width / 2), Math.abs(box.right - ring.left - ring.width / 2));
            const dy = Math.max(Math.abs(box.top - ring.top - ring.height / 2), Math.abs(box.bottom - ring.top - ring.height / 2));
            if (Math.hypot(dx, dy) > innerDiameter / 2 + 1) failures.push({ ...row, reason: `${name} text overlaps the donut stroke` });
          }
          if (valueStyle.whiteSpace !== 'nowrap') failures.push({ ...row, reason: 'percentage can wrap' });
        }
      }
    }
  }
  for (const font of ['Arial, sans-serif', 'system-ui, sans-serif']) {
    for (const width of [320, 390, 560]) {
      for (const percent of [0, 9, 67, 100]) {
        const heights = rows.filter(r => r.font === font && r.width === width && r.percent === percent).map(r => r.groupHeight);
        if (Math.max(...heights) - Math.min(...heights) > 0.5) failures.push({ font, width, percent, reason: 'theme line-height moves percentage layout', heights });
      }
    }
  }
  host.remove();
  return { passed: failures.length === 0, cases: rows.length, failures: failures.slice(0, 8), failureCount: failures.length };
};
