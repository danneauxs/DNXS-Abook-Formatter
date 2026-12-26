// ==UserScript==
// @name         Send book metadata to abook
// @namespace    https://abook.link/
// @version      1.0.2
// @description  Send the selected Google Books or Goodreads edition to abook for review.
// @match        https://books.google.com/books*
// @match        https://www.google.com/books*
// @match        https://www.goodreads.com/book/show/*
// @match        https://goodreads.com/book/show/*
// @connect      127.0.0.1
// @connect      books.google.com
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_deleteValue
// @run-at       document-idle
// @noframes
// ==/UserScript==

(function () {
  "use strict";

  const endpoint = "http://127.0.0.1:8766/metadata";
  const codeKey = "abook-browser-import-code";
  const page = new URL(location.href);
  const goodreads = /^(www\.)?goodreads\.com$/.test(page.hostname);
  const bookPage = goodreads
    ? /^\/book\/show\/\d+[^/]*$/.test(page.pathname)
    : /^\/books\/edition\/[^/]+\/[^/]+$/.test(page.pathname) ||
      (/^\/books\/?$/.test(page.pathname) && Boolean(page.searchParams.get("id")));

  if (!bookPage) return;

  function meta(doc, key) {
    return Array.from(doc.querySelectorAll("meta")).find((tag) =>
      ["name", "property", "itemprop"].some((attr) => tag.getAttribute(attr) === key)
    )?.content || "";
  }

  function readText(doc, selector) {
    const node = doc.querySelector(selector);
    return (node?.innerText || node?.textContent || "").trim();
  }

  function plainText(value) {
    const node = new DOMParser().parseFromString(value || "", "text/html").body;
    node.querySelectorAll("br, p, li").forEach((block) => block.append("\n"));
    return node.textContent.trim();
  }

  function bookData(doc) {
    const pending = [];
    for (const script of doc.querySelectorAll('script[type="application/ld+json"]')) {
      try {
        pending.push(JSON.parse(script.textContent));
      } catch {
        // A malformed script does not prevent reading other metadata blocks.
      }
    }
    while (pending.length) {
      const item = pending.shift();
      if (!item || typeof item !== "object") continue;
      if (Array.isArray(item)) {
        pending.push(...item);
        continue;
      }
      if ([item["@type"]].flat().includes("Book")) return item;
      pending.push(item["@graph"], item.mainEntity);
    }
    return {};
  }

  function names(value) {
    return [value].flat().map((item) => typeof item === "string" ? item : item?.name)
      .filter(Boolean).join(", ");
  }

  function coverUrl(value) {
    if (!value) return "";
    try {
      const image = new URL(value, location.href);
      if (image.protocol === "http:") image.protocol = "https:";
      return image.protocol === "https:" && !image.username ? image.href : "";
    } catch {
      return "";
    }
  }

  function googleEditionTitle() {
    const slug = page.pathname.match(/^\/books\/edition\/([^/]+)\/[^/]+$/)?.[1];
    if (!slug) return "";
    try {
      return decodeURIComponent(slug).replace(/_+/g, " ").trim();
    } catch {
      return "";
    }
  }

  function extractMetadata(doc) {
    const book = bookData(doc);
    const image = [book.image].flat()[0];
    const cover = typeof image === "string" ? image : image?.url || image?.contentUrl;
    const data = {
      source: goodreads ? "Goodreads" : "Google Books",
      source_url: page.origin + page.pathname + (!goodreads && page.searchParams.has("id")
        ? "?id=" + encodeURIComponent(page.searchParams.get("id")) : ""),
      title: readText(doc, goodreads ? "h1[data-testid=bookTitle]" : "h1.booktitle, #bookTitle, h1[itemprop=name]") ||
        book.name || meta(doc, "og:title") || meta(doc, "title") || (goodreads ? "" : googleEditionTitle()),
      author: names(book.author) || readText(doc, goodreads ? ".ContributorLink__name"
        : ".bookinfo_sectionwrap a[href*='inauthor:'], #bookAuthors") || meta(doc, "book:author") || meta(doc, "author"),
      publisher: names(book.publisher) || meta(doc, "publisher") || (goodreads ? ""
        : readText(doc, ".bookinfo_sectionwrap > div:nth-child(2) > span:first-child")),
      description: plainText(book.description) || readText(doc, goodreads
        ? '[data-testid="description"] .Formatted' : "#synopsistext, #synopsis, [itemprop=description]") ||
        meta(doc, "og:description") || meta(doc, "description"),
      cover_url: coverUrl(cover || meta(doc, "og:image") ||
        doc.querySelector("#bookcover img, img#cover")?.getAttribute("src")),
    };
    data.title = data.title.replace(/\s*[-–|]\s*Google Books\s*$/i, "").trim();
    for (const key of ["title", "author", "publisher"]) {
      data[key] = data[key].trim().slice(0, 500);
    }
    data.description = data.description.slice(0, 16000);
    if (data.cover_url.length > 2048) data.cover_url = "";
    return data;
  }

  async function fillGoogleEditionDetails(data) {
    const id = page.pathname.match(/^\/books\/edition\/[^/]+\/([\w-]+)$/)?.[1];
    if (goodreads || !id || data.author || data.description || data.publisher) return;
    const url = new URL("https://books.google.com/books");
    url.search = new URLSearchParams({id, hl: page.searchParams.get("hl") || "en"});
    const html = await new Promise((resolve) => {
      GM_xmlhttpRequest({
        method: "GET",
        url: url.href,
        timeout: 4500,
        anonymous: true,
        onload: (response) => resolve(response.status === 200 ? response.responseText : ""),
        onerror: () => resolve(""),
        ontimeout: () => resolve(""),
        onabort: () => resolve(""),
      });
    });
    if (!html) return;
    const details = extractMetadata(new DOMParser().parseFromString(html, "text/html"));
    for (const key of ["author", "publisher", "description", "cover_url"]) {
      if (!data[key] && details[key]) data[key] = details[key];
    }
  }

  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Send to abook";
  Object.assign(button.style, {
    position: "fixed", right: "18px", bottom: "18px", zIndex: "2147483647",
    padding: "10px 14px", border: "1px solid #254764", borderRadius: "6px",
    background: "#153754", color: "#fff", font: "600 14px system-ui", cursor: "pointer",
  });
  document.body.append(button);

  button.addEventListener("click", async () => {
    const data = extractMetadata(document);
    if (!data.title) {
      alert("No book title found. Open a book edition and try again.");
      return;
    }
    const code = GM_getValue(codeKey, "") ||
      prompt("Click Copy import code in abook, then paste the code here.")?.trim();
    if (!code) return;
    button.disabled = true;
    button.textContent = "Sending…";
    await fillGoogleEditionDetails(data);
    const finish = (label) => {
      button.disabled = false;
      button.textContent = label;
    };
    const unavailable = () => {
      finish("Send to abook");
      alert("Could not reach abook. Open abook and click Copy import code, then retry.");
    };
    GM_xmlhttpRequest({
      method: "POST",
      url: endpoint,
      headers: {"Content-Type": "application/json", "X-Abook-Import-Code": code},
      data: JSON.stringify(data),
      timeout: 5000,
      anonymous: true,
      onload(response) {
        finish(response.status === 202 ? "Sent · review in abook" : "Send to abook");
        if (response.status === 202) {
          GM_setValue(codeKey, code);
        } else if (response.status === 403) {
          GM_deleteValue(codeKey);
          alert("The import code expired. Copy a fresh code in abook and click Send to abook again.");
        } else {
          alert("abook could not accept the import (HTTP " + response.status + ").");
        }
      },
      onerror: unavailable,
      ontimeout: unavailable,
    });
  });
})();
