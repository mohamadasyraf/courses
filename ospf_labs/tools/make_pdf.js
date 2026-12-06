// Render guide/OSPF_Lab_Guide.html to PDF with Playwright/Chromium.
//   node tools/make_pdf.js
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const html = path.resolve(__dirname, '..', 'guide', 'OSPF_Lab_Guide.html');
  const pdf = path.resolve(__dirname, '..', 'guide', 'OSPF_Lab_Guide.pdf');
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + html);
  await page.evaluate(() => document.querySelectorAll('details').forEach(d => (d.open = true)));
  await page.emulateMedia({ media: 'print' });
  await page.pdf({
    path: pdf, format: 'A4', printBackground: true,
    margin: { top: '14mm', bottom: '16mm', left: '12mm', right: '12mm' },
    displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="font-size:8px;width:100%;text-align:center;color:#888">OSPF Lab Guide - page <span class="pageNumber"></span> / <span class="totalPages"></span></div>',
  });
  await browser.close();
  console.log('wrote', pdf);
})();
