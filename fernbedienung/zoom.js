/* 8.0.159: Am Fernseher gibt es keinen Zoom. Zoomt jemand mit Strg+Plus/Strg+Mausrad (Tastatur, Funk-Maus),
   stellt die Erweiterung sofort wieder 100 % ein - sonst passen Seiten nicht mehr auf den Bildschirm. */
chrome.tabs.onZoomChange.addListener(({ tabId, newZoomFactor }) => {
  if (Math.abs(newZoomFactor - 1) > 0.001) chrome.tabs.setZoom(tabId, 0).catch(() => {});
});
