import assert from "node:assert/strict";
import { chromium } from "@playwright/test";
const base = process.env.NETLAB_CHECK_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({channel: process.env.NETLAB_CHECK_BROWSER || "msedge",headless: true});
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", error=>errors.push(error.message));
  await page.goto(base);
  await page.getByRole("heading",{name:"课程实验工作台"}).waitFor();
  assert.equal(await page.locator(".labcard").count(),19);
  async function run(lab, heading) {
    await page.goto(base+"/#lab/"+lab);
    await page.getByRole("button",{name:/运行归档核验|复核已有数据/}).click();
    await page.getByRole("heading",{name:heading}).waitFor();
  }
  await run("07", "分片重组与字节缺口");
  await page.getByLabel("演示中忽略的分片").selectOption({ index:2 });
  await page.locator("p[aria-live='polite']").filter({hasText:"[1480, 2960)"}).waitFor();
  await run("09", "TCP 累计确认与重复字节");
  assert.deepEqual(errors,[]);
  console.log("19课目录通过；公开分片缺口与累计ACK交互通过。");
} finally {await browser.close();}
