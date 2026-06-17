// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const ui = window.SFG.validator.ui;
  const domain = window.SFG.domain.validator;
  const {escapeHtml} = window.SFG.shared;

  function createValidatorResultRenderer(elements, state, translate) {
    function renderResult(file, expectedId, validation) {
      const detected = validation.detectedId || (validation.ok ? validation.id : null);
      const plain = createPlainResult(file, expectedId, validation, detected);
      state.lastResultPlain = plain;
      elements.copyResultBtn.disabled = false;
      elements.copyResultBtn.textContent = translate("copyResult");

      const statusClass = validation.ok ? "alert-success" : "alert-danger";
      const statusText = validation.ok ? translate("valid") : translate("invalid");
      const checkItems = validation.checks.map((item) => renderCheckItem(item)).join("");

      elements.result.className = "result-box";
      elements.result.innerHTML = `
        <div class="alert ${statusClass} py-2 px-3 mb-3" role="alert">${escapeHtml(statusText)}</div>
        <dl class="row small mb-3">
          <dt class="col-sm-4">${escapeHtml(translate("file"))}</dt><dd class="col-sm-8">${escapeHtml(file.name)}</dd>
          <dt class="col-sm-4">${escapeHtml(translate("size"))}</dt><dd class="col-sm-8">${file.size} ${escapeHtml(translate("bytes"))}</dd>
          <dt class="col-sm-4">${escapeHtml(translate("mime"))}</dt><dd class="col-sm-8">${escapeHtml(file.type || translate("unknown"))}</dd>
          <dt class="col-sm-4">${escapeHtml(translate("expected"))}</dt><dd class="col-sm-8">${escapeHtml(expectedId === "auto" ? translate("auto") : formatLabel(expectedId))}</dd>
          <dt class="col-sm-4">${escapeHtml(translate("detected"))}</dt><dd class="col-sm-8">${escapeHtml(detected ? formatLabel(detected) : translate("unknown"))}</dd>
        </dl>
        <div class="fw-semibold small">${escapeHtml(translate("checks"))}</div>
        <ul class="check-list small">${checkItems}</ul>
      `;
    }

    function renderMessage(message, isError = true) {
      state.lastResultPlain = message;
      elements.copyResultBtn.disabled = false;
      elements.copyResultBtn.textContent = translate("copyResult");
      elements.result.className = "result-box";
      elements.result.innerHTML = `<div class="alert ${isError ? "alert-danger" : "alert-info"} mb-0" role="alert">${escapeHtml(message)}</div>`;
    }

    function createPlainResult(file, expectedId, validation, detected) {
      const lines = [];
      lines.push(validation.ok ? translate("valid") : translate("invalid"));
      lines.push(`${translate("file")}: ${file.name}`);
      lines.push(`${translate("size")}: ${file.size} ${translate("bytes")}`);
      lines.push(`${translate("mime")}: ${file.type || translate("unknown")}`);
      lines.push(`${translate("expected")}: ${expectedId === "auto" ? translate("auto") : formatLabel(expectedId)}`);
      lines.push(`${translate("detected")}: ${detected ? formatLabel(detected) : translate("unknown")}`);
      lines.push(`${translate("checks")}:`);
      for (const item of validation.checks) {
        lines.push(`- ${item.ok ? "OK" : "FAIL"}: ${item.label}`);
      }
      return lines.join("\n");
    }

    function renderCheckItem(item) {
      const marker = item.ok ? "✓" : "✗";
      const textClass = item.ok ? "text-success" : "text-danger";
      return `<li><span class="${textClass} fw-bold">${marker}</span> ${escapeHtml(item.label)}</li>`;
    }

    function formatLabel(id) {
      const format = domain.formatById(id);
      return format ? format.label : translate("unknown");
    }

    return {renderResult, renderMessage};
  }

  ui.createValidatorResultRenderer = createValidatorResultRenderer;
})();
