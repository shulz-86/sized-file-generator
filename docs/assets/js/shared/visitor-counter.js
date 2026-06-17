// author: Grigory Olshanskaya (c) 2026
"use strict";

(function () {
  const counter = document.getElementById("visitorCounter");

  if (!counter) {
    return;
  }

  const documentRef = document;
  const locationWithoutProtocol = window.location.href.slice(7);
  const referrerWithoutProtocol = documentRef.referrer.slice(7);
  const colorDepth = screen.colorDepth ? screen.colorDepth : screen.pixelDepth;

  const image = document.createElement("img");
  image.src = "http://hostciti.net/stat/stat.php?i=252&col=ffffff&tc=ffffff"
    + "&d=" + encodeURIComponent(colorDepth)
    + "&w=" + encodeURIComponent(screen.width)
    + "&h=" + encodeURIComponent(screen.height)
    + "&r=" + escape(locationWithoutProtocol)
    + "&n=" + escape(referrerWithoutProtocol);
  image.width = 79;
  image.height = 13;
  image.border = 0;
  image.alt = "";
  image.loading = "lazy";
  image.referrerPolicy = "no-referrer-when-downgrade";

  counter.appendChild(image);
})();
