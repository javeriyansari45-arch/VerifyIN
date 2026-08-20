document.addEventListener("DOMContentLoaded", function () {

    /* =====================================================
       MOBILE SIDEBAR
    ===================================================== */

    const menuButton = document.getElementById("mobileMenuBtn");
    const sidebar = document.getElementById("sidebar");

    if (menuButton && sidebar) {
        menuButton.addEventListener("click", function () {
            sidebar.classList.toggle("open");
        });
    }


    /* =====================================================
       CLOSE SIDEBAR WHEN NAVIGATION LINK IS CLICKED
    ===================================================== */

    const navItems = document.querySelectorAll(".sidebar-nav .nav-item");

    navItems.forEach(function (item) {
        item.addEventListener("click", function () {

            if (window.innerWidth <= 900 && sidebar) {
                sidebar.classList.remove("open");
            }

        });
    });


    /* =====================================================
       GLOBAL SEARCH
    ===================================================== */

    const searchInput = document.getElementById("globalSearch");

    if (searchInput) {

        searchInput.addEventListener("keydown", function (event) {

            if (event.key === "Enter") {

                const searchValue = searchInput.value.trim();

                if (searchValue !== "") {
                    console.log("Search:", searchValue);
                }

            }

        });

    }


    /* =====================================================
       INGREDIENT TEXTAREA
    ===================================================== */

    const textarea = document.getElementById("ingredients");

    if (textarea) {

        // Automatically expand textarea as the user types
        textarea.addEventListener("input", function () {

            this.style.height = "auto";
            this.style.height = this.scrollHeight + "px";

        });

    }


    /* =====================================================
       INGREDIENT CHECK FORM
    ===================================================== */

    const form = document.querySelector(".upload-form");
    const submitButton = document.querySelector(".scan-submit-btn");

    if (form && textarea && submitButton) {

        form.addEventListener("submit", function (event) {

            const ingredients = textarea.value.trim();

            if (ingredients.length === 0) {
                event.preventDefault();

                textarea.focus();

                return;
            }

            // Prevent accidental double submission
            submitButton.disabled = true;

            const originalContent = submitButton.innerHTML;

            submitButton.innerHTML = `
                <span class="material-symbols-outlined">
                    progress_activity
                </span>
                Checking...
            `;

            /*
             * The Flask form submission continues normally.
             * The button is only disabled to prevent duplicate requests.
             */

        });

    }


    /* =====================================================
       SMOOTH SCROLL TO RESULTS
    ===================================================== */

    const analysisCard = document.querySelector(".analysis-card");

    if (analysisCard) {

        // Only scroll when an actual result exists
        setTimeout(function () {

            if (window.innerWidth <= 900) {
                analysisCard.scrollIntoView({
                    behavior: "smooth",
                    block: "start"
                });
            }

        }, 150);

    }


    /* =====================================================
       RESULT ANIMATION
    ===================================================== */

    const ingredients = document.querySelectorAll(".ingredient");

    ingredients.forEach(function (ingredient, index) {

        ingredient.style.opacity = "0";
        ingredient.style.transform = "translateY(12px)";

        setTimeout(function () {

            ingredient.style.transition =
                "opacity 0.35s ease, transform 0.35s ease";

            ingredient.style.opacity = "1";
            ingredient.style.transform = "translateY(0)";

        }, 100 + (index * 80));

    });


    /* =====================================================
       SAFE RESULT ANIMATION
    ===================================================== */

    const safeResult = document.querySelector(".safe-result");

    if (safeResult) {

        safeResult.style.opacity = "0";
        safeResult.style.transform = "translateY(12px)";

        setTimeout(function () {

            safeResult.style.transition =
                "opacity 0.4s ease, transform 0.4s ease";

            safeResult.style.opacity = "1";
            safeResult.style.transform = "translateY(0)";

        }, 100);

    }

});