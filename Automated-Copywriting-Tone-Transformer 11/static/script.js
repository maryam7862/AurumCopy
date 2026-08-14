// Automated Copywriting & Tone Transformer — frontend logic
// Collects form values, sends them to Flask, and displays the result.

const productNameInput = document.getElementById("product_name");
const productDescriptionInput = document.getElementById("product_description");
const platformSelect = document.getElementById("platform");
const toneSelect = document.getElementById("tone");
const temperatureInput = document.getElementById("temperature");
const temperatureValue = document.getElementById("temperature_value");
const topPInput = document.getElementById("top_p");
const topPValue = document.getElementById("top_p_value");

const generateBtn = document.getElementById("generate_btn");
const resetBtn = document.getElementById("reset_btn");
const copyBtn = document.getElementById("copy_btn");

const errorMessage = document.getElementById("error_message");
const outputEmpty = document.getElementById("output_empty");
const outputResult = document.getElementById("output_result");
const outputText = document.getElementById("output_text");

function updateSliderVisual(slider, valueLabel) {
  if (!slider || !valueLabel) return;
  const min = Number(slider.min || 0);
  const max = Number(slider.max || 1);
  const percent = ((Number(slider.value) - min) / (max - min)) * 100;
  slider.style.setProperty("--fill", `${percent}%`);
  valueLabel.textContent = slider.value;
}

function showError(message) {
  if (!errorMessage) return;
  errorMessage.textContent = message;
  errorMessage.hidden = false;
}

function clearError() {
  if (!errorMessage) return;
  errorMessage.hidden = true;
  errorMessage.textContent = "";
}

function setLoading(isLoading) {
  if (generateBtn) generateBtn.disabled = isLoading;
  if (outputEmpty) outputEmpty.hidden = isLoading;
  if (outputResult) outputResult.hidden = isLoading;
}

function initializeUiState() {
  clearError();
  if (outputEmpty) outputEmpty.hidden = false;
  if (outputResult) outputResult.hidden = true;
  if (generateBtn) generateBtn.disabled = false;
}

async function handleGenerate() {
  if (!productNameInput || !productDescriptionInput || !platformSelect || !toneSelect || !temperatureInput || !topPInput) {
    return;
  }

  clearError();

  const payload = {
    product_name: productNameInput.value.trim(),
    product_description: productDescriptionInput.value.trim(),
    platform: platformSelect.value,
    tone: toneSelect.value,
    temperature: parseFloat(temperatureInput.value),
    top_p: parseFloat(topPInput.value),
  };

  if (!payload.product_name) {
    showError("Please enter a Product Name.");
    if (outputEmpty) outputEmpty.hidden = false;
    if (outputResult) outputResult.hidden = true;
    return;
  }

  if (!payload.product_description) {
    showError("Please enter a Product Description.");
    if (outputEmpty) outputEmpty.hidden = false;
    if (outputResult) outputResult.hidden = true;
    return;
  }

  setLoading(true);

  try {
    const response = await fetch("/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    const data = await response.json();

    if (!response.ok || !data.success) {
      showError(data.error || "Something went wrong. Please try again.");
      if (outputEmpty) outputEmpty.hidden = false;
      if (outputResult) outputResult.hidden = true;
      setLoading(false);
      return;
    }

    if (outputText) outputText.textContent = data.generated_text;
    if (outputResult) outputResult.hidden = false;
    if (outputEmpty) outputEmpty.hidden = true;
    setLoading(false);
  } catch (err) {
    showError("Could not reach the server. Please check your connection and try again.");
    if (outputEmpty) outputEmpty.hidden = false;
    if (outputResult) outputResult.hidden = true;
    setLoading(false);
  }
}

function handleReset() {
  if (productNameInput) productNameInput.value = "";
  if (productDescriptionInput) productDescriptionInput.value = "";
  if (platformSelect) platformSelect.selectedIndex = 0;
  if (toneSelect) toneSelect.selectedIndex = 0;
  if (temperatureInput) temperatureInput.value = 0.7;
  if (temperatureValue) temperatureValue.textContent = "0.7";
  if (topPInput) topPInput.value = 0.9;
  if (topPValue) topPValue.textContent = "0.9";

  clearError();
  if (outputResult) outputResult.hidden = true;
  if (outputEmpty) outputEmpty.hidden = false;
}

async function handleCopy() {
  if (!copyBtn || !outputText) return;
  try {
    await navigator.clipboard.writeText(outputText.textContent);
    const originalLabel = copyBtn.textContent;
    copyBtn.textContent = "Copied!";
    setTimeout(() => { copyBtn.textContent = originalLabel; }, 1500);
  } catch (err) {
    showError("Could not copy text automatically. Please select and copy it manually.");
  }
}

function bindEvents() {
  if (temperatureInput && temperatureValue) {
    temperatureInput.addEventListener("input", () => updateSliderVisual(temperatureInput, temperatureValue));
  }
  if (topPInput && topPValue) {
    topPInput.addEventListener("input", () => updateSliderVisual(topPInput, topPValue));
  }
  if (generateBtn) generateBtn.addEventListener("click", handleGenerate);
  if (resetBtn) resetBtn.addEventListener("click", handleReset);
  if (copyBtn) copyBtn.addEventListener("click", handleCopy);
}

function init() {
  updateSliderVisual(temperatureInput, temperatureValue);
  updateSliderVisual(topPInput, topPValue);
  initializeUiState();
  bindEvents();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}
