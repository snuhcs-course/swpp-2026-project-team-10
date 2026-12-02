// AI-generated with Claude Code, 2026-11-28, reviewed by Jaewan Park
// A social feed's post, for feed-light, feed-dark, and post-marks: the app's top bar, the end of the post above, the
// post (a header with an avatar and a handle, the photo full width, the actions, likes, a caption), the top of the
// next post, and the app's tabs. The photo keeps its aspect within what feeds allow, 4:5 to 1.91:1, and is cropped
// beyond that (object-fit: cover).
"use strict";

const Feed = (() => {
  const TEXT = {
    en: {
      home: "Home",
      posts: "Posts",
      likes: (n) => `${n} likes`,
      likedBy: (who, n) => `Liked by <b>${who}</b> and <b>${n} others</b>`,
      comments: (n) => `View all ${n} comments`,
      hours: (n) => `${n} hours ago`,
      days: (n) => `${n} days ago`,
      date: (d) => `November ${d}`,
      places: ["Seaside park", "Old town", "City center", "Riverside"],
    },
    ko: {
      home: "홈",
      posts: "게시물",
      likes: (n) => `좋아요 ${n}개`,
      likedBy: (who, n) => `<b>${who}</b>님 외 <b>${n}명</b>이 좋아합니다`,
      comments: (n) => `댓글 ${n}개 모두 보기`,
      hours: (n) => `${n}시간 전`,
      days: (n) => `${n}일 전`,
      date: (d) => `11월 ${d}일`,
      places: ["바닷가 공원", "구시가지", "시내", "강변"],
    },
  };
  // The shapes a feed shows a photo in, as width over height.
  const TALLEST = 4 / 5;
  const WIDEST = 1.91;
  const shown = (size) => (size ? Math.min(WIDEST, Math.max(TALLEST, size.width / size.height)) : Pix.pick([TALLEST, 1]));

  function actions(T, carousel) {
    const row = Pix.el(
      "div",
      "actions",
      Pix.icon("heart") + Pix.icon("comment") + Pix.icon("send") + `<span class="end">${Pix.icon("bookmark")}</span>`,
    );
    if (carousel) {
      const dots = Pix.el("div", "dots");
      for (let i = 1; i <= carousel.count; i++) dots.append(Pix.el("i", i === carousel.at ? "on" : ""));
      row.append(dots);
    }
    return row;
  }

  function text(T, lang, who) {
    const n = Pix.int(3, 4800);
    const likes = Pix.chance(0.5) ? T.likes(Pix.number(n)) : T.likedBy(Pix.handle(), Pix.number(n));
    const when = Pix.pick([() => T.hours(Pix.int(1, 23)), () => T.days(Pix.int(1, 6)), () => T.date(Pix.int(1, 27))])();
    const lines = [
      Pix.el("div", "line", likes),
      Pix.el("div", "line", `<b>${who}</b> ${Pix.caption(lang)}`),
    ];
    if (Pix.chance(0.7)) lines.push(Pix.el("div", "line muted", T.comments(Pix.int(2, 140))));
    lines.push(Pix.el("div", "when", when));
    return lines;
  }

  function header(T, who) {
    const head = Pix.el("header", "post-head");
    head.append(Pix.avatar(32, who));
    const place = Pix.chance(0.4) ? `<span>${Pix.pick(T.places)}</span>` : "";
    head.append(Pix.el("div", "who", `<b>${who}</b>${place}`));
    head.insertAdjacentHTML("beforeend", Pix.icon("more", 22, { fill: true }));
    return head;
  }

  /** The post; [photo] is the image's URL or colour, [size] its natural size, [carousel] the counter and dots. */
  function post(T, lang, { photo, size, candidate, carousel }) {
    const article = Pix.el("article", "post");
    const who = Pix.handle();
    article.append(header(T, who));
    const media = Pix.el("div", "media");
    media.style.height = `${Math.round(innerWidth / shown(size))}px`;
    const image = Pix.picture(photo, candidate ? "candidate" : "");
    if (candidate) image.id = "photo";
    media.append(image);
    if (carousel) {
      media.append(Pix.el("span", "chip", `${carousel.at}/${carousel.count}`));
      if (carousel.tagged) media.insertAdjacentHTML("beforeend", `<span class="tag">${Pix.icon("person", 15, { fill: true })}</span>`);
    }
    article.append(media, actions(T, carousel), ...text(T, lang, who));
    return { article, media };
  }

  async function render({ dark, carousel }) {
    document.body.className = dark ? "dark" : "light";
    const fg = dark ? "#f5f5f5" : "#0c1014";
    const bg = dark ? "#000" : "#fff";
    const ui = Pix.choose("ui", ["en", "ko"]);
    const lang = Pix.choose("text", ["en", "ko"]);
    const T = TEXT[ui];
    const [size, nextSize] = await Promise.all([Pix.size(Pix.photo), Pix.size(Pix.others[0] || "#8a9bb0")]);

    const top = Pix.el("header", "top");
    if (Pix.choose("top", ["home", "post"]) === "home") {
      top.innerHTML = `<span class="word">${T.home}</span><span class="end">${Pix.icon("heart")}${Pix.icon("send")}</span>`;
    } else {
      top.innerHTML = `${Pix.icon("back")}<span class="title">${T.posts}</span>`;
    }
    const main = Pix.el("div", "main");
    const scroll = Pix.el("div", "scroll");
    main.append(scroll);

    // The end of the post above, which shows when the user stopped scrolling a little early.
    const tail = Pix.el("div", "tail");
    tail.append(actions(T, null), ...text(T, lang, Pix.handle()));
    const marks = carousel
      ? { count: Pix.int(2, 5), tagged: Pix.chance(0.5) }
      : null;
    if (marks) marks.at = Pix.int(1, marks.count);
    const current = post(T, lang, { photo: Pix.photo, size, candidate: true, carousel: marks });
    const next = post(T, lang, { photo: Pix.others[0] || "#8a9bb0", size: nextSize, candidate: false, carousel: null });
    scroll.append(tail, current.article, next.article);

    const tabs = Pix.el(
      "nav",
      "tabs",
      Pix.icon("home", 25, { fill: true }) + Pix.icon("search", 25) + Pix.icon("plusSquare", 25) + Pix.icon("video", 25),
    );
    tabs.append(Pix.avatar(26, "t"));
    document.body.append(Pix.statusBar({ fg, bg }), top, main, tabs, Pix.navBar({ fg, bg }));

    await Pix.done(() => {
      // The post's header a little below the top bar, with its photo whole on the screen.
      const photoBottom = current.media.offsetTop + current.media.offsetHeight;
      const room = main.clientHeight - photoBottom - 6;
      const offset = Math.max(0, Math.min(room, current.article.offsetTop, Math.floor(130 * Pix.random() ** 2)));
      scroll.style.top = `${offset - current.article.offsetTop}px`;
      Pix.options.offset = offset;
    });
  }

  return { render };
})();
