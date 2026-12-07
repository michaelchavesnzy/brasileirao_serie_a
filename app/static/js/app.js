/* Brasileirão · Análises — tema, navegação entre times e gráficos (ECharts). */
(function () {
  "use strict";

  const raiz = document.documentElement;
  let instancias = [];

  // ---------- Tema ----------
  function temaAtual() {
    if (raiz.dataset.theme) return raiz.dataset.theme;
    return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function alternarTema() {
    const novo = temaAtual() === "dark" ? "light" : "dark";
    raiz.dataset.theme = novo;
    localStorage.setItem("tema", novo);
    renderizar();
  }

  // ---------- Paleta lida do CSS ----------
  function cores() {
    const css = getComputedStyle(raiz);
    const v = (n) => css.getPropertyValue(n).trim();
    return {
      texto: v("--texto"), texto2: v("--texto-2"), texto3: v("--texto-3"),
      grade: v("--grade"), eixo: v("--eixo"), superficie: v("--superficie"),
      s: [v("--serie-1"), v("--serie-2"), v("--serie-3"), v("--serie-4"), v("--serie-5"), v("--serie-6")],
      zLiberta: v("--z-liberta"), zPre: v("--z-pre"), zZ4: v("--z-z4"),
    };
  }

  function base(c) {
    return {
      textStyle: { fontFamily: getComputedStyle(document.body).fontFamily, color: c.texto2 },
      grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
      tooltip: {
        backgroundColor: c.superficie, borderColor: c.grade, borderWidth: 1,
        textStyle: { color: c.texto, fontSize: 12 }, extraCssText: "border-radius:10px;box-shadow:0 6px 24px rgba(0,0,0,.12);",
      },
      animationDuration: 500,
    };
  }

  const eixoCat = (c, dados, extra) => Object.assign({
    type: "category", data: dados, axisLine: { lineStyle: { color: c.eixo } }, axisTick: { show: false },
    axisLabel: { color: c.texto2, fontSize: 11 },
  }, extra || {});
  const eixoVal = (c, extra) => Object.assign({
    type: "value", splitLine: { lineStyle: { color: c.grade } }, axisLabel: { color: c.texto2, fontSize: 11 },
    nameTextStyle: { color: c.texto3, fontSize: 11 },
  }, extra || {});
  const legenda = (c) => ({ top: 0, left: 0, icon: "roundRect", itemWidth: 12, itemHeight: 4, textStyle: { color: c.texto2, fontSize: 12 } });

  // ---------- Gráficos ----------
  const graficos = {
    corrida(d, c) {
      const { rodadas, series } = d.corrida;
      return {
        legend: Object.assign(legenda(c), { type: "scroll" }),
        tooltip: { trigger: "axis", order: "valueDesc" },
        xAxis: eixoCat(c, rodadas, { name: "rodada", nameLocation: "middle", nameGap: 28, nameTextStyle: { color: c.texto3 } }),
        yAxis: eixoVal(c, { scale: true }),
        grid: { left: 8, right: 16, top: 40, bottom: 28, containLabel: true },
        series: series.map((s, i) => ({
          name: s.sigla, type: "line", data: s.pontos, showSymbol: false, smooth: 0.2,
          lineStyle: { width: 2 }, color: c.s[i % c.s.length], emphasis: { focus: "series" },
        })),
      };
    },

    ataque_defesa(d, c) {
      const pts = d.ataque_defesa;
      const media = (k) => pts.reduce((a, p) => a + p[k], 0) / (pts.length || 1);
      return {
        tooltip: {
          trigger: "item",
          formatter: (p) => `<b>${p.data.nome}</b> (${p.data.posicao}º)<br>Marcados/j: ${p.data.value[0].toFixed(2)}<br>Sofridos/j: ${p.data.value[1].toFixed(2)}`,
        },
        grid: { left: 8, right: 24, top: 16, bottom: 30, containLabel: true },
        xAxis: eixoVal(c, { scale: true, name: "gols marcados por jogo →", nameLocation: "middle", nameGap: 26 }),
        yAxis: eixoVal(c, { scale: true, inverse: true, name: "← sofridos por jogo", nameLocation: "middle", nameGap: 36 }),
        series: [{
          type: "scatter", symbolSize: 12, color: c.s[0],
          itemStyle: { borderColor: c.superficie, borderWidth: 2 },
          label: { show: true, formatter: (p) => p.data.sigla, position: "right", color: c.texto2, fontSize: 10 },
          labelLayout: { hideOverlap: true },
          data: pts.map((p) => ({ value: [p.gm_j, p.gc_j], nome: p.nome, sigla: p.sigla, posicao: p.posicao })),
          markLine: {
            silent: true, symbol: "none", lineStyle: { color: c.eixo, type: "dashed" }, label: { show: false },
            data: [{ xAxis: media("gm_j") }, { yAxis: media("gc_j") }],
          },
        }],
      };
    },

    gols_rodada(d, c) {
      const g = d.gols_rodada;
      return {
        tooltip: { trigger: "axis", formatter: (p) => `Rodada ${p[0].name}<br><b>${p[0].value.toFixed(2)}</b> gols/jogo` },
        grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
        xAxis: eixoCat(c, g.map((x) => x.rodada)),
        yAxis: eixoVal(c),
        series: [{
          type: "bar", data: g.map((x) => x.media), color: c.s[0], barMaxWidth: 14,
          itemStyle: { borderRadius: [4, 4, 0, 0] },
          markLine: {
            silent: true, symbol: "none", lineStyle: { color: c.texto3, type: "dashed" },
            label: { formatter: (p) => `média ${p.value.toFixed(2)}`, color: c.texto2, fontSize: 11, position: "insideEndTop" },
            data: [{ type: "average" }],
          },
        }],
      };
    },

    radar(d, c) {
      const r = d.radar;
      return {
        legend: Object.assign(legenda(c), { left: "center" }),
        tooltip: { trigger: "item" },
        radar: {
          indicator: r.eixos, radius: "66%", center: ["50%", "56%"], splitNumber: 4,
          axisName: { color: c.texto2, fontSize: 12 },
          splitLine: { lineStyle: { color: c.grade } }, splitArea: { show: false },
          axisLine: { lineStyle: { color: c.grade } },
        },
        series: [{
          type: "radar", symbolSize: 6,
          data: [
            { name: d.sigla, value: r.time, lineStyle: { width: 2, color: c.s[0] }, itemStyle: { color: c.s[0] }, areaStyle: { color: c.s[0], opacity: 0.18 } },
            { name: "Média da liga", value: r.media, lineStyle: { width: 2, type: "dashed", color: c.s[1] }, itemStyle: { color: c.s[1] } },
          ],
        }],
      };
    },

    posicao(d, c) {
      const e = d.evolucao, n = e.total_times;
      const faixa = (de, ate, cor, nome) => [{ yAxis: de - 0.5, itemStyle: { color: cor, opacity: 0.08 }, name: nome }, { yAxis: ate + 0.5 }];
      return {
        tooltip: { trigger: "axis", formatter: (p) => `Rodada ${p[0].name}<br><b>${p[0].value}º</b> lugar` },
        grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
        xAxis: eixoCat(c, e.rodadas, { boundaryGap: false }),
        yAxis: eixoVal(c, { inverse: true, min: 1, max: n, interval: n > 10 ? 4 : 1, axisLabel: { color: c.texto2, formatter: "{value}º" } }),
        series: [{
          type: "line", data: e.posicao, step: "middle", showSymbol: false, color: c.s[0], lineStyle: { width: 2.5 },
          markArea: {
            silent: true, label: { color: c.texto3, fontSize: 10, position: "insideRight" },
            data: [faixa(1, 4, c.zLiberta, "G4"), faixa(5, 6, c.zPre, "Pré"), faixa(n - 3, n, c.zZ4, "Z4")],
          },
        }],
      };
    },

    pontos(d, c) {
      const e = d.evolucao;
      const ref = (nome, dados, tipo) => ({
        name: nome, type: "line", data: dados, showSymbol: false, color: c.texto3,
        lineStyle: { width: 1.5, type: tipo }, emphasis: { disabled: true },
      });
      return {
        legend: legenda(c),
        tooltip: { trigger: "axis", order: "valueDesc" },
        grid: { left: 8, right: 16, top: 40, bottom: 8, containLabel: true },
        xAxis: eixoCat(c, e.rodadas, { boundaryGap: false }),
        yAxis: eixoVal(c),
        series: [
          { name: d.sigla, type: "line", data: e.pontos, showSymbol: false, color: c.s[0], lineStyle: { width: 3 },
            areaStyle: { color: c.s[0], opacity: 0.08 }, z: 5 },
          ref("Líder", e.lider, "solid"),
          ref("4º colocado", e.g4, "dashed"),
          ref(`${e.total_times - 3}º colocado`, e.z4, "dotted"),
        ],
      };
    },

    gols_jogo(d, c) {
      const j = d.por_rodada;
      return {
        legend: legenda(c),
        tooltip: {
          trigger: "axis",
          formatter: (p) => {
            const x = j[p[0].dataIndex];
            const r = { V: "Vitória", E: "Empate", D: "Derrota" }[x.resultado];
            return `Rodada ${x.rodada} · ${x.mando === "casa" ? "x" : "@"} ${x.adv_sigla}<br><b>${x.gm} × ${x.gc}</b> · ${r}`;
          },
        },
        grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
        xAxis: eixoCat(c, j.map((x) => x.rodada)),
        yAxis: eixoVal(c, { axisLabel: { color: c.texto2, formatter: (v) => Math.abs(v) }, minInterval: 1 }),
        series: [
          { name: "Marcados", type: "bar", stack: "g", data: j.map((x) => x.gm), color: c.s[0], barMaxWidth: 14, itemStyle: { borderRadius: [4, 4, 0, 0] } },
          { name: "Sofridos", type: "bar", stack: "g", data: j.map((x) => -x.gc), color: c.s[1], barMaxWidth: 14, itemStyle: { borderRadius: [0, 0, 4, 4] } },
        ],
      };
    },

    projecao(d, c) {
      const p = d.projecao;
      const cortes = [["Z4", p.corte_z4], ["G6", p.corte_g6], ["G4", p.corte_g4], ["Líder", p.lider]];
      const max = Math.max(p.maximo, p.lider) + 4;
      return {
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
        grid: { left: 8, right: 24, top: 44, bottom: 8, containLabel: true },
        yAxis: eixoCat(c, ["Atual", "Ritmo temporada", "Ritmo recente", "Máximo possível"], { inverse: true }),
        xAxis: eixoVal(c, { min: 0, max: Math.ceil(max / 10) * 10 }),
        series: [{
          type: "bar", barWidth: 14, color: c.s[0], name: "Pontos",
          data: [d.pontos_atual, p.ritmo_temporada, p.ritmo_recente, { value: p.maximo, itemStyle: { opacity: 0.35 } }],
          itemStyle: { borderRadius: [0, 4, 4, 0] },
          label: { show: true, position: "right", color: c.texto, fontWeight: 600, fontSize: 11 },
          markLine: {
            silent: true, symbol: "none", lineStyle: { color: c.texto3, type: "dashed" },
            label: { formatter: (x) => x.name, position: "start", color: c.texto2, fontSize: 10 },
            // Linhas muito próximas dividem um único rótulo (ex.: "G6 · G4")
            data: cortes.sort((a, b) => a[1] - b[1]).map(([nome, v], i, arr) => {
              const proximoPerto = i + 1 < arr.length && arr[i + 1][1] - v < 5;
              const anteriorPerto = i > 0 && v - arr[i - 1][1] < 5;
              const rotulo = anteriorPerto ? "" : proximoPerto ? `${nome} · ${arr[i + 1][0]}` : nome;
              return { name: rotulo, xAxis: v };
            }),
          },
        }],
      };
    },

    gols_dist(d, c) {
      const g = d.gols_dist;
      return {
        legend: legenda(c),
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
        grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
        xAxis: eixoCat(c, ["0 gols", "1 gol", "2 gols", "3+ gols"]),
        yAxis: eixoVal(c, { minInterval: 1 }),
        series: [
          { name: "Marcados", type: "bar", data: g.marcados, color: c.s[0], barMaxWidth: 22, barGap: "8%", itemStyle: { borderRadius: [4, 4, 0, 0] } },
          { name: "Sofridos", type: "bar", data: g.sofridos, color: c.s[1], barMaxWidth: 22, itemStyle: { borderRadius: [4, 4, 0, 0] } },
        ],
      };
    },
  };

  function renderizar() {
    instancias.forEach((i) => i.dispose());
    instancias = [];
    const fonte = document.getElementById("dados-graficos");
    if (!fonte || !window.echarts) return;
    const dados = JSON.parse(fonte.textContent);
    const c = cores();
    document.querySelectorAll("[data-grafico]").forEach((el) => {
      const fn = graficos[el.dataset.grafico];
      if (!fn) return;
      // Restauração do histórico do HTMX traz o SVG antigo: limpa antes de redesenhar
      el.innerHTML = "";
      el.removeAttribute("_echarts_instance_");
      const chart = echarts.init(el, null, { renderer: "svg" });
      chart.setOption(Object.assign(base(c), fn(dados, c)));
      instancias.push(chart);
    });
  }

  // ---------- Navegação ----------
  function irParaTime(id) {
    if (!id) return;
    const url = `/time/${id}`;
    if (window.htmx) htmx.ajax("GET", url, { target: "#conteudo", swap: "innerHTML" }).then(() => history.pushState({}, "", url));
    else location.href = url;
  }

  function aposTroca() {
    const pag = document.querySelector(".pagina-time");
    const sel = document.getElementById("seletor-time");
    if (pag) {
      document.title = pag.dataset.titulo;
      if (sel) sel.value = pag.dataset.idTime;
    } else if (sel) {
      sel.value = "";
    }
    document.querySelectorAll(".nav__link").forEach((a) => a.classList.toggle("is-ativo", !pag && location.pathname === "/"));
    window.scrollTo({ top: 0, behavior: "smooth" });
    renderizar();
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("tema")?.addEventListener("click", alternarTema);
    document.getElementById("seletor-time")?.addEventListener("change", (e) => irParaTime(e.target.value));
    document.body.addEventListener("htmx:afterSwap", (e) => { if (e.detail.target.id === "conteudo") aposTroca(); });
    // Voltar/avançar do navegador: o HTMX restaura o HTML, os gráficos são refeitos
    document.body.addEventListener("htmx:historyRestore", aposTroca);
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (!raiz.dataset.theme) renderizar(); });
    let t;
    window.addEventListener("resize", () => { clearTimeout(t); t = setTimeout(() => instancias.forEach((i) => i.resize()), 120); });
    renderizar();
  });
})();
