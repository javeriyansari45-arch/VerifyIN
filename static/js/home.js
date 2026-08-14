document.addEventListener("DOMContentLoaded", function () {

    /* =====================================================
       MOBILE SIDEBAR
    ===================================================== */

    const menuButton =
        document.querySelector(".mobile-menu-button");

    const sidebar =
        document.querySelector(".sidebar");


    if (menuButton && sidebar) {

        menuButton.addEventListener("click", function () {

            sidebar.classList.toggle("open");

        });

    }


    /* =====================================================
       CLOSE SIDEBAR WHEN CLICKING OUTSIDE
    ===================================================== */

    document.addEventListener("click", function (event) {

        if (!sidebar || !menuButton) {
            return;
        }

        if (
            sidebar.classList.contains("open") &&
            !sidebar.contains(event.target) &&
            !menuButton.contains(event.target)
        ) {

            sidebar.classList.remove("open");

        }

    });


    /* =====================================================
       SEARCH
    ===================================================== */

    const searchInput =
        document.querySelector(".global-search input");

    const scanItems =
        document.querySelectorAll(".scan-item");


    if (searchInput) {

        searchInput.addEventListener("input", function () {

            const query =
                searchInput.value
                    .trim()
                    .toLowerCase();


            scanItems.forEach(function (item) {

                const searchText =
                    item.dataset.search || "";


                if (
                    searchText
                        .toLowerCase()
                        .includes(query)
                ) {

                    item.style.display = "";

                } else {

                    item.style.display = "none";

                }

            });

        });

    }


    /* =====================================================
       PRODUCT FLOATING ANIMATION
    ===================================================== */

    const products =
        document.querySelectorAll(".product");


    products.forEach(function (product, index) {

        let direction = index % 2 === 0 ? 1 : -1;

        let amount = 2 + (index % 3);


        setInterval(function () {

            if (
                product.matches(":hover")
            ) {
                return;
            }


            product.animate(
                [
                    {
                        translate: "0 0"
                    },

                    {
                        translate:
                            `0 ${amount * direction}px`
                    },

                    {
                        translate: "0 0"
                    }
                ],
                {
                    duration: 3500 + index * 250,
                    easing: "ease-in-out"
                }
            );

        }, 3500 + index * 250);

    });


    /* =====================================================
       NOTIFICATION
    ===================================================== */

    const notificationButton =
        document.querySelector(".notification-button");


    if (notificationButton) {

        notificationButton.addEventListener(
            "click",
            function () {

                const dot =
                    document.querySelector(".notification-dot");


                if (dot) {

                    dot.style.display = "none";

                }

            }
        );

    }


    /* =====================================================
       ACTION CARD RIPPLE
    ===================================================== */

    const actionCards =
        document.querySelectorAll(".action-card");


    actionCards.forEach(function (card) {

        card.addEventListener("click", function (event) {

            const ripple =
                document.createElement("span");


            ripple.classList.add("click-ripple");


            const rect =
                card.getBoundingClientRect();


            ripple.style.left =
                `${event.clientX - rect.left}px`;


            ripple.style.top =
                `${event.clientY - rect.top}px`;


            card.appendChild(ripple);


            setTimeout(function () {

                ripple.remove();

            }, 600);

        });

    });


    /* =====================================================
       REPORT BUTTON
    ===================================================== */

    const reportButton =
        document.querySelector(".report-button");


    if (reportButton) {

        reportButton.addEventListener(
            "click",
            function () {

                alert(
                    "Report an Issue feature will be available here."
                );

            }
        );

    }


    /* =====================================================
       SETTINGS BUTTON
    ===================================================== */

    const settingsButton =
        document.querySelector(".settings-button");


    if (settingsButton) {

        settingsButton.addEventListener(
            "click",
            function () {

                alert(
                    "Settings will be available here."
                );

            }
        );

    }


    /* =====================================================
       IMAGE ERROR HANDLING
    ===================================================== */

    const images =
        document.querySelectorAll("img");


    images.forEach(function (image) {

        image.addEventListener(
            "error",
            function () {

                console.warn(
                    "Image could not be loaded:",
                    image.src
                );

                image.style.opacity = "0.25";

            }
        );

    });


});