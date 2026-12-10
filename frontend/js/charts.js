
(function () {
  const charts = new Map();
  const observer = new ResizeObserver(resizeCharts);

  function palette() {
    const css = getComputedStyle(document.documentElement);

    return {
      primary: css.getPropertyValue("--primary").trim(),
      text: css.getPropertyValue("--text").trim(),
      muted: css.getPropertyValue("--muted").trim(),
      border: css.getPropertyValue("--border").trim(),
      surface: css.getPropertyValue("--surface").trim(),
    };
  }

  function render(container, buildOptions) {
    if (!window.echarts || !container.clientWidth) return false;

    let entry = charts.get(container);

    if (!entry || !entry.host.isConnected) {
      if (entry) entry.chart.dispose();

      const host = document.createElement("div");
      host.className = "interactive-chart";
      container.replaceChildren(host);

      entry = {
        host,
        chart: echarts.init(host, null, { renderer: "svg" }),
      };

      charts.set(container, entry);
      observer.observe(container);
    }

    entry.buildOptions = buildOptions;
    update(entry);
    return true;
  }

  function update(entry) {
    const colors = palette();

    entry.chart.setOption({
      backgroundColor: "transparent",
      animationDuration: 600,
      textStyle: {
        fontFamily: "Inter, system-ui, sans-serif",
        color: colors.text,
      },
      ...entry.buildOptions(colors),
    }, true);

    entry.chart.resize();
  }

  function pipeline(container, stages) {
    return render(container, (colors) => ({
      color: [colors.primary],

      tooltip: {
        trigger: "item",
        renderMode: "richText",
        formatter: (item) =>
          `${item.name}\n${item.value} opportunities\n${item.data.money}`,
      },

      grid: {
        top: 20,
        left: 36,
        right: 16,
        bottom: 45,
      },

      xAxis: {
        type: "category",
        data: stages.map((stage) => stage.label),
        axisLabel: { color: colors.muted },
        axisTick: { show: false },
        axisLine: { lineStyle: { color: colors.border } },
      },

      yAxis: {
        type: "value",
        minInterval: 1,
        axisLabel: { color: colors.muted },
        splitLine: {
          lineStyle: { color: colors.border, type: "dashed" },
        },
      },

      series: [{
        type: "bar",
        barMaxWidth: 48,
        data: stages.map((stage) => ({
          value: stage.count,
          money: stage.money,
        })),
        itemStyle: {
          borderRadius: [6, 6, 0, 0],
        },
        label: {
          show: true,
          position: "top",
          color: colors.text,
        },
      }],
    }));
  }

  function industries(container, industries) {
    return render(container, (colors) => ({
      color: [colors.primary],

      tooltip: {
        trigger: "item",
        renderMode: "richText",
      },

      grid: {
        top: 10,
        left: 115,
        right: 30,
        bottom: 20,
      },

      xAxis: {
        type: "value",
        minInterval: 1,
        splitLine: {
          lineStyle: { color: colors.border, type: "dashed" },
        },
        axisLabel: { color: colors.muted },
      },

      yAxis: {
        type: "category",
        inverse: true,
        data: industries.map(([name]) => name),
        axisTick: { show: false },
        axisLine: { show: false },
        axisLabel: {
          color: colors.muted,
          width: 100,
          overflow: "truncate",
        },
      },

      series: [{
        type: "bar",
        barMaxWidth: 20,
        data: industries.map(([, count]) => count),
        itemStyle: { borderRadius: [0, 5, 5, 0] },
        label: {
          show: true,
          position: "right",
          color: colors.text,
        },
      }],
    }));
  }

  function resizeCharts() {
    for (const [container, entry] of charts) {
      if (container.clientWidth && entry.host.isConnected) {
        entry.chart.resize();
      }
    }
  }

  window.addEventListener("resize", resizeCharts);
  window.addEventListener("beforeprint", resizeCharts);
  window.addEventListener("afterprint", resizeCharts);
  window.addEventListener("recon:navigate", resizeCharts);

  new MutationObserver(() => {
    for (const [container, entry] of charts) {
      if (container.clientWidth && entry.host.isConnected) {
        update(entry);
      }
    }
  }).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });

  window.ReconCharts = { pipeline, industries };
})();
