document.addEventListener("DOMContentLoaded", function () {
  // 1. Live PDF filename preview, drag-and-drop styling, and client-side size hint
  const fileInput = document.querySelector("[data-resume-file-input]");
  const dropzone = document.querySelector("[data-upload-dropzone]");
  const fileInfo = document.querySelector("[data-file-feedback]");

  function updateFileFeedback(file) {
    if (!fileInfo) return;
    if (!file) {
      fileInfo.textContent = "PDF format only, up to 5 MB.";
      fileInfo.classList.remove("text-danger", "text-success");
      return;
    }

    const sizeMb = file.size / (1024 * 1024);
    const maxMb = Number(fileInput.dataset.maxMb || 5);
    const isPdf = file.name.toLowerCase().endsWith(".pdf");

    if (!isPdf) {
      fileInfo.textContent = `Selected "${file.name}" — please choose a .pdf file.`;
      fileInfo.classList.add("text-danger");
      fileInfo.classList.remove("text-success");
    } else if (sizeMb > maxMb) {
      fileInfo.textContent = `Selected "${file.name}" (${sizeMb.toFixed(1)} MB) — exceeds ${maxMb} MB limit.`;
      fileInfo.classList.add("text-danger");
      fileInfo.classList.remove("text-success");
    } else {
      fileInfo.textContent = `Ready to analyze: ${file.name} (${sizeMb.toFixed(2)} MB)`;
      fileInfo.classList.add("text-success");
      fileInfo.classList.remove("text-danger");
    }
  }

  if (fileInput) {
    fileInput.addEventListener("change", function () {
      updateFileFeedback(fileInput.files && fileInput.files[0]);
    });
  }

  if (dropzone && fileInput) {
    ["dragenter", "dragover"].forEach(function (eventName) {
      dropzone.addEventListener(eventName, function (event) {
        event.preventDefault();
        dropzone.classList.add("is-dragover");
      });
    });

    ["dragleave", "drop"].forEach(function (eventName) {
      dropzone.addEventListener(eventName, function (event) {
        event.preventDefault();
        dropzone.classList.remove("is-dragover");
      });
    });

    dropzone.addEventListener("drop", function (event) {
      if (event.dataTransfer && event.dataTransfer.files.length > 0) {
        fileInput.files = event.dataTransfer.files;
        updateFileFeedback(fileInput.files[0]);
      }
    });
  }

  // 2. Job description live character counter
  const jdTextarea = document.querySelector("[data-jd-input]");
  const jdCounter = document.querySelector("[data-jd-counter]");
  if (jdTextarea && jdCounter) {
    const maxLen = Number(jdTextarea.getAttribute("maxlength") || 20000);
    const updateCounter = function () {
      const len = jdTextarea.value.length;
      jdCounter.textContent = `${len.toLocaleString()} / ${maxLen.toLocaleString()} characters`;
    };
    jdTextarea.addEventListener("input", updateCounter);
    updateCounter();
  }

  // 3. Submit loading feedback on analyze form
  const analyzeForm = document.querySelector("[data-analyze-form]");
  if (analyzeForm) {
    analyzeForm.addEventListener("submit", function () {
      const submitBtn = analyzeForm.querySelector("[data-submit-btn]");
      if (submitBtn && analyzeForm.checkValidity()) {
        submitBtn.disabled = true;
        submitBtn.innerHTML =
          '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Analyzing resume...';
      }
    });
  }

  // 4. Score ring data attribute binding (avoids inline dynamic CSS parsing issues)
  document.querySelectorAll(".score-ring[data-score]").forEach(function (el) {
    const score = Math.max(0, Math.min(100, Number(el.dataset.score) || 0));
    el.style.setProperty("--score", score.toString());
  });
});
