// AI-generated with Claude Code, 2026-11-28, reviewed by Jaewan Park
// The parts every screenshot template shares (Testing Documentation 3.1, the screenshot's cut): the query's values, a
// seeded random, the phone's status and navigation bars, icons, avatars, and the boxes eval_screenshots.py reads.
//
// Query: photo (the candidate's URL), others (other images' URLs or #rrggbb colour blocks, joined by |), and seed.
// Without them a template shows sample scenes, for a look in a browser. When the page is ready, window.pixBoxes holds `photo` (the box of the photo to cut, in CSS px, or null),
// `appears` (every box where the candidate is seen), and `options` (the choices the seed made), and window.pixReady
// is true.
"use strict";

const Pix = (() => {
  const query = new URLSearchParams(location.search);
  const photo = query.get("photo") || "../scenes/s01.jpg";
  const others = (query.get("others") || "../scenes/s02.jpg|#9fb4c7|../scenes/s04.jpg|../scenes/s05.jpg|#c9b79c")
    .split("|")
    .filter(Boolean);
  const options = {};

  // mulberry32: the same seed gives the same screen.
  let state = Number(query.get("seed") || 280) >>> 0;
  function random() {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  const pick = (list) => list[Math.floor(random() * list.length)];
  const int = (low, high) => low + Math.floor(random() * (high - low + 1));
  const chance = (p) => random() < p;
  function shuffle(list) {
    const copy = [...list];
    for (let i = copy.length - 1; i > 0; i--) {
      const j = Math.floor(random() * (i + 1));
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  }
  /** A choice the script records with the screenshot. */
  function choose(name, list) {
    const value = pick(list);
    options[name] = value;
    return value;
  }

  // Generic accounts and words only: no real person, app, or brand.
  const handles = shuffle([1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `test${n}`));
  let handleIndex = 0;
  const handle = () => handles[handleIndex++ % handles.length];
  const CAPTIONS = {
    en: [
      "Sunny afternoon by the water",
      "Weekend walk",
      "Golden hour",
      "A good day out",
      "Finally made it here",
      "Coffee break",
      "Spring is here",
      "Late summer evening",
      "Day trip",
      "Blue skies all day",
    ],
    ko: [
      "오늘 날씨 최고",
      "주말 나들이",
      "산책하기 좋은 날",
      "여행 첫날",
      "노을이 예뻤던 날",
      "오랜만에 외출",
      "바람이 시원했던 날",
      "다시 오고 싶은 곳",
      "커피 한 잔의 여유",
      "봄이 왔어요",
    ],
  };
  const caption = (lang) => pick(CAPTIONS[lang]);
  const AVATAR_COLOURS = [
    "#e57373", "#f06292", "#ba68c8", "#7986cb", "#4fc3f7",
    "#4db6ac", "#81c784", "#ffb74d", "#a1887f", "#90a4ae",
  ];
  const number = (n) => n.toLocaleString("en-US");

  function el(tag, className, html) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (html !== undefined) node.innerHTML = html;
    return node;
  }

  const PATHS = {
    heart: '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8z"/>',
    comment: '<path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8z"/>',
    send: '<path d="M22 2 11 13"/><path d="M22 2l-7 20-4-9-9-4z"/>',
    bookmark: '<path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>',
    more: '<circle cx="5" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="19" cy="12" r="1.3"/>',
    moreVertical: '<circle cx="12" cy="5" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="12" cy="19" r="1.3"/>',
    back: '<path d="M19 12H5"/><path d="M12 19l-7-7 7-7"/>',
    chevronLeft: '<path d="M15 18l-6-6 6-6"/>',
    chevronDown: '<path d="M6 9l6 6 6-6"/>',
    close: '<path d="M18 6 6 18"/><path d="M6 6l12 12"/>',
    search: '<circle cx="11" cy="11" r="7.5"/><path d="M21 21l-4.6-4.6"/>',
    plusSquare: '<rect x="3" y="3" width="18" height="18" rx="5"/><path d="M12 8v8"/><path d="M8 12h8"/>',
    plus: '<path d="M12 5v14"/><path d="M5 12h14"/>',
    home: '<path d="M3 10l9-7 9 7v10a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    video: '<rect x="2.5" y="2.5" width="19" height="19" rx="5"/><path d="M10 8.5l5.5 3.5-5.5 3.5z"/>',
    menu: '<path d="M3 6h18"/><path d="M3 12h18"/><path d="M3 18h18"/>',
    share: '<circle cx="18" cy="5" r="2.6"/><circle cx="6" cy="12" r="2.6"/><circle cx="18" cy="19" r="2.6"/><path d="M8.4 13.4l7.2 4.2"/><path d="M15.6 6.4l-7.2 4.2"/>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/>',
    lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    grid: '<rect x="3" y="3" width="18" height="18" rx="1"/><path d="M9 3v18"/><path d="M15 3v18"/><path d="M3 9h18"/><path d="M3 15h18"/>',
    tagged: '<rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="12" cy="10" r="3"/><path d="M6.5 19a5.5 5.5 0 0 1 11 0"/>',
    smile: '<circle cx="12" cy="12" r="9.5"/><path d="M8 14.5s1.5 2 4 2 4-2 4-2"/><path d="M9 9.5h.01"/><path d="M15 9.5h.01"/>',
    image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>',
    globe: '<circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19"/><path d="M12 2.5a14.5 14.5 0 0 1 0 19a14.5 14.5 0 0 1 0-19z"/>',
    tune: '<path d="M4 7h10"/><path d="M18 7h2"/><circle cx="16" cy="7" r="2"/><path d="M4 17h2"/><path d="M10 17h10"/><circle cx="8" cy="17" r="2"/>',
    mic: '<rect x="9" y="2.5" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3.5"/>',
    camera: '<path d="M4 7h3l2-3h6l2 3h3a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="4"/>',
    person: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0z"/>',
  };
  /** An inline SVG icon, drawn with lines of currentColor, or filled with it. */
  function icon(name, size = 24, { fill = false, width = 1.9 } = {}) {
    const paint = fill
      ? 'fill="currentColor" stroke="currentColor"'
      : `fill="none" stroke="currentColor" stroke-width="${width}"`;
    return (
      `<svg class="icon" width="${size}" height="${size}" viewBox="0 0 24 24" ${paint} ` +
      `stroke-linecap="round" stroke-linejoin="round">${PATHS[name]}</svg>`
    );
  }

  /** A coloured circle with the handle's initial. */
  function avatar(size, name) {
    const node = el("div", "avatar", (name || "t")[0].toUpperCase());
    node.style.cssText = `width:${size}px;height:${size}px;background:${pick(AVATAR_COLOURS)};font-size:${Math.round(size * 0.45)}px`;
    return node;
  }

  /** An <img> of [src], or a plain colour block for a #rrggbb [src]. */
  function picture(src, className = "") {
    if (src.startsWith("#")) {
      const block = el("div", `block ${className}`);
      block.style.background = src;
      return block;
    }
    const img = el("img", className);
    img.src = src;
    img.alt = "";
    return img;
  }

  /** The image's natural width and height; a colour block has none. */
  function size(src) {
    if (src.startsWith("#")) return Promise.resolve(null);
    const img = new Image();
    img.src = src;
    return img.decode().then(() => ({ width: img.naturalWidth, height: img.naturalHeight }));
  }

  /** Android's status bar: the time and a few notification icons on the left; Wi-Fi, signal, and battery on the right. */
  function statusBar({ fg, bg }) {
    const height = choose("statusBar", [24, 28, 32]);
    const hour = int(7, 23);
    const minute = String(int(0, 59)).padStart(2, "0");
    const clock = choose("clock", ["24h", "12h"]) === "24h" ? `${hour}:${minute}` : `${hour % 12 || 12}:${minute}`;
    const notes = [
      '<svg width="12" height="12" viewBox="0 0 12 12" fill="currentColor"><path d="M1 2.5A1.5 1.5 0 0 1 2.5 1h7A1.5 1.5 0 0 1 11 2.5v5A1.5 1.5 0 0 1 9.5 9H4l-3 2.5z"/></svg>',
      '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="6" cy="6" r="4.5"/><circle cx="6" cy="6" r="1.5" fill="currentColor"/></svg>',
      '<svg width="13" height="12" viewBox="0 0 13 12" fill="none" stroke="currentColor" stroke-width="1.4"><rect x="1" y="2" width="11" height="8" rx="1.5"/><path d="M1.5 3l5 3.5 5-3.5"/></svg>',
    ];
    const level = int(12, 100);
    const wifi =
      '<svg width="16" height="12" viewBox="0 0 16 12" fill="currentColor"><path d="M8 11.6.4 3.4a11 11 0 0 1 15.2 0z"/></svg>';
    const signal =
      '<svg width="13" height="12" viewBox="0 0 13 12" fill="currentColor"><path d="M12.5.5v11H1.5z"/></svg>';
    const fillWidth = Math.max(2, Math.round((17 * level) / 100));
    const battery =
      `<svg width="24" height="12" viewBox="0 0 24 12"><rect x=".75" y=".75" width="20" height="10.5" rx="3" ` +
      `fill="none" stroke="currentColor" stroke-opacity=".45" stroke-width="1.3"/>` +
      `<rect x="2.3" y="2.3" width="${fillWidth}" height="7.4" rx="1.6" fill="currentColor"/>` +
      `<path d="M22.3 4.2v3.6a1.8 1.8 0 0 0 0-3.6z" fill="currentColor" fill-opacity=".45"/></svg>`;
    const percent = chance(0.5) ? `<span class="percent">${level}%</span>` : "";
    const shown = shuffle(notes).slice(0, int(0, 2)).join("");
    const bar = el(
      "div",
      "status",
      `<span class="time">${clock}</span><span class="notes">${shown}</span>` +
        `<span class="icons">${wifi}${signal}${percent}${battery}</span>`,
    );
    bar.style.cssText = `height:${height}px;color:${fg};background:${bg}`;
    return bar;
  }

  /** Android's navigation: the gesture handle, or the three buttons. */
  function navBar({ fg, bg }) {
    const kind = choose("navigation", ["gesture", "buttons"]);
    const bar = el("div", `nav ${kind}`);
    bar.style.cssText = `color:${fg};background:${bg}`;
    if (kind === "gesture") {
      bar.innerHTML = '<span class="pill"></span>';
    } else {
      bar.innerHTML =
        '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M5 4v12M10 4v12M15 4v12"/></svg>' +
        '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="3" width="14" height="14" rx="4"/></svg>' +
        '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12.5 4 6.5 10l6 6"/></svg>';
    }
    return bar;
  }

  /** The part of [el]'s box that its clipping ancestors and the screen let through, or null. */
  function visible(box, node) {
    let { left, top, right, bottom } = box;
    for (let a = node.parentElement; a; a = a.parentElement) {
      const style = getComputedStyle(a);
      if (style.overflowX === "visible" && style.overflowY === "visible") continue;
      const clip = a.getBoundingClientRect();
      left = Math.max(left, clip.left);
      top = Math.max(top, clip.top);
      right = Math.min(right, clip.right);
      bottom = Math.min(bottom, clip.bottom);
    }
    left = Math.max(left, 0);
    top = Math.max(top, 0);
    right = Math.min(right, innerWidth);
    bottom = Math.min(bottom, innerHeight);
    return right > left && bottom > top ? { left, top, right, bottom } : null;
  }

  /** Where an image's pixels are on screen: the fitted rect for object-fit: contain, else the element's box. */
  function imageBox(node) {
    const box = node.getBoundingClientRect();
    if (node.tagName === "IMG" && getComputedStyle(node).objectFit === "contain" && node.naturalWidth) {
      const scale = Math.min(box.width / node.naturalWidth, box.height / node.naturalHeight);
      const width = node.naturalWidth * scale;
      const height = node.naturalHeight * scale;
      const left = box.left + (box.width - width) / 2;
      const top = box.top + (box.height - height) / 2;
      return { left, top, right: left + width, bottom: top + height };
    }
    return { left: box.left, top: box.top, right: box.right, bottom: box.bottom };
  }

  /**
   * Fits [img] whole inside [panel] and centres it, as object-fit: contain does, but on whole CSS pixels: a contained
   * image at a half pixel is painted up to a pixel away from where its box says. An odd margin loses a pixel of the
   * image's side to keep both margins equal.
   */
  function contain(img, panel) {
    panel.style.display = "flow-root"; // so the image's margin stays inside the panel
    const width = panel.clientWidth;
    const height = panel.clientHeight;
    const scale = Math.min(width / img.naturalWidth, height / img.naturalHeight);
    let w = Math.min(width, Math.round(img.naturalWidth * scale));
    let h = Math.min(height, Math.round(img.naturalHeight * scale));
    w -= (width - w) % 2;
    h -= (height - h) % 2;
    img.style.cssText += `;object-fit:cover;width:${w}px;height:${h}px;margin:${(height - h) / 2}px ${(width - w) / 2}px`;
  }

  const loaded = () => Promise.all([...document.images].map((img) => img.decode().catch(() => {})));
  const frame = () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));

  /**
   * Waits for the fonts and images, runs [layout] (which may place things by the images' sizes or add images), and
   * publishes the boxes: #photo is the photo to cut, and every .candidate shows the candidate.
   */
  async function done(layout) {
    await document.fonts.ready;
    await loaded();
    if (layout) await layout();
    await loaded();
    await frame();
    const target = document.getElementById("photo");
    window.pixBoxes = {
      photo: target ? visible(imageBox(target), target) : null,
      appears: [...document.querySelectorAll(".candidate")].map((node) => visible(imageBox(node), node)).filter(Boolean),
      options,
    };
    window.pixReady = true;
  }

  return {
    photo, others, options, random, pick, int, chance, shuffle, choose, handle, caption, number, el, icon,
    avatar, picture, size, statusBar, navBar, contain, done,
  };
})();
