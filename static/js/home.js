document.addEventListener("DOMContentLoaded", () => {

    /* =========================
       MOBILE SIDEBAR
    ========================= */

    const menuButton = document.querySelector(".mobile-menu-button");
    const sidebar = document.querySelector(".sidebar");

    if (menuButton && sidebar) {
        menuButton.addEventListener("click", () => {
            sidebar.classList.toggle("open");
        });
    }


    /* =========================
       FILE UPLOAD PREVIEW
    ========================= */

    const fileInputs = document.querySelectorAll(
        'input[type="file"]'
    );

    fileInputs.forEach((input) => {

        input.addEventListener("change", () => {

            const file = input.files[0];

            if (!file) {
                return;
            }

            const uploadArea =
                input.closest(
                    ".upload-area, .large-upload, .evidence-upload"
                );

            if (!uploadArea) {
                return;
            }

            const fileName = uploadArea.querySelector(
                ".selected-file"
            );

            if (fileName) {
                fileName.textContent = file.name;
            }

            uploadArea.classList.add("has-file");

        });

    });


    /* =========================
       DRAG & DROP
    ========================= */

    const uploadAreas = document.querySelectorAll(
        ".upload-area, .large-upload, .evidence-upload"
    );

    uploadAreas.forEach((area) => {

        area.addEventListener("dragover", (event) => {

            event.preventDefault();

            area.classList.add("dragging");

        });


        area.addEventListener("dragleave", () => {

            area.classList.remove("dragging");

        });


        area.addEventListener("drop", (event) => {

            event.preventDefault();

            area.classList.remove("dragging");

            const input =
                area.querySelector('input[type="file"]');

            if (!input) {
                return;
            }

            const files = event.dataTransfer.files;

            if (files.length > 0) {

                input.files = files;

                input.dispatchEvent(
                    new Event("change")
                );

            }

        });

    });


    /* =========================
       IMAGE PREVIEW
    ========================= */

    fileInputs.forEach((input) => {

        input.addEventListener("change", () => {

            const file = input.files[0];

            if (!file || !file.type.startsWith("image/")) {
                return;
            }

            const uploadArea =
                input.closest(
                    ".upload-area, .large-upload, .evidence-upload"
                );

            if (!uploadArea) {
                return;
            }

            let preview =
                uploadArea.querySelector(".image-preview");

            if (!preview) {

                preview =
                    document.createElement("img");

                preview.className =
                    "image-preview";

                uploadArea.appendChild(preview);

            }

            preview.src =
                URL.createObjectURL(file);

        });

    });


    /* =========================
       ISSUE OPTION SELECTION
    ========================= */

    const issueOptions =
        document.querySelectorAll(".issue-option");

    issueOptions.forEach((option) => {

        const radio =
            option.querySelector('input[type="radio"]');

        if (!radio) {
            return;
        }

        radio.addEventListener("change", () => {

            issueOptions.forEach((item) => {
                item.classList.remove("selected");
            });

            option.classList.add("selected");

        });

    });


    /* =========================
       FORM SUBMIT LOADING
    ========================= */

    const forms =
        document.querySelectorAll("form");

    forms.forEach((form) => {

        form.addEventListener("submit", (event) => {

            const button =
                form.querySelector(
                    'button[type="submit"]'
                );

            if (!button) {
                return;
            }

            button.classList.add("loading");

            button.dataset.originalText =
                button.innerHTML;

            button.innerHTML =
                `<span class="button-spinner"></span>
                 Processing...`;

            button.disabled = true;

        });

    });


    /* =========================
       TEXTAREA CHARACTER COUNT
    ========================= */

    const textareas =
        document.querySelectorAll(
            "textarea[maxlength]"
        );

    textareas.forEach((textarea) => {

        const maxLength =
            textarea.getAttribute("maxlength");

        const counter =
            document.createElement("div");

        counter.className =
            "character-counter";

        counter.textContent =
            `0 / ${maxLength}`;

        textarea.parentElement.appendChild(counter);


        textarea.addEventListener("input", () => {

            counter.textContent =
                `${textarea.value.length} / ${maxLength}`;

        });

    });


    /* =========================
       FILTER DROPDOWN
    ========================= */

    const filter =
        document.querySelector(
            ".filter select"
        );

    const complaintRows =
        document.querySelectorAll(
            ".complaint-row"
        );

    if (filter && complaintRows.length) {

        filter.addEventListener("change", () => {

            const selected =
                filter.value.toLowerCase();

            complaintRows.forEach((row) => {

                const status =
                    row.querySelector(
                        ".complaint-status"
                    );

                if (!status) {
                    return;
                }

                const statusText =
                    status.textContent
                    .trim()
                    .toLowerCase();

                if (
                    selected === "all status" ||
                    statusText.includes(selected)
                ) {

                    row.style.display = "";

                } else {

                    row.style.display = "none";

                }

            });

        });

    }


    /* =========================
       SIMPLE SEARCH
    ========================= */

    const searchInput =
        document.querySelector(
            ".global-search input"
        );

    if (searchInput) {

        searchInput.addEventListener(
            "input",
            () => {

                const query =
                    searchInput.value
                    .trim()
                    .toLowerCase();

                const searchableItems =
                    document.querySelectorAll(
                        "[data-search]"
                    );

                searchableItems.forEach((item) => {

                    const text =
                        item.dataset.search
                        .toLowerCase();

                    item.style.display =
                        text.includes(query)
                            ? ""
                            : "none";

                });

            }
        );

    }


    /* =========================
       NOTIFICATION BUTTON
    ========================= */

    const notificationButton =
        document.querySelector(
            ".notification-button"
        );

    if (notificationButton) {

        notificationButton.addEventListener(
            "click",
            () => {

                notificationButton
                    .classList.toggle("active");

            }
        );

    }


    /* =========================
       SMOOTH SCROLL
    ========================= */

    document.querySelectorAll(
        'a[href^="#"]'
    ).forEach((link) => {

        link.addEventListener(
            "click",
            (event) => {

                const targetId =
                    link.getAttribute("href");

                if (
                    !targetId ||
                    targetId === "#"
                ) {
                    return;
                }

                const target =
                    document.querySelector(
                        targetId
                    );

                if (!target) {
                    return;
                }

                event.preventDefault();

                target.scrollIntoView({
                    behavior: "smooth",
                    block: "start"
                });

            }
        );

    });

});