// static/map.js
(async function(){
  const API = window.SWACCH.apiReports;
  const REPORT_URL = window.SWACCH.reportEndpoint;
  const loggedIn = window.SWACCH.loggedIn === 'true' || window.SWACCH.loggedIn === true;

  // init map
  const map = L.map('map').setView([22.5726, 88.3639], 12);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors'
  }).addTo(map);

  // load existing reports
  async function loadReports(){
    const res = await fetch(API);
    const items = await res.json();
    items.forEach(it=>{
      if(it.lat && it.lon){
        const marker = L.marker([it.lat, it.lon]).addTo(map);
        let content = <b>Reported</b><br>${it.description || ''}<br>${it.created_at}<br>Status: ${it.status};
        if(it.image){
          content += <br><img src="${it.image}" width="180">;
        }
        marker.bindPopup(content);
      }
    });
  }

  await loadReports();

  // If logged in, allow click to report
  if(loggedIn){
    let tempMarker = null;
    map.on('click', function(e){
      const lat = e.latlng.lat;
      const lon = e.latlng.lng;
      if(tempMarker) map.removeLayer(tempMarker);
      tempMarker = L.marker([lat,lon], {draggable:true}).addTo(map).bindPopup('Drag if needed and submit report').openPopup();

      // show a small prompt overlay using prompt()
      setTimeout(async ()=>{
        const description = prompt("Describe the waste (optional):");
        // optionally get file via hidden input? we'll use fetch POST without image for simplicity
        const form = new FormData();
        form.append('lat', lat);
        form.append('lon', lon);
        form.append('description', description || '');
        // no image in this simple UI; you can improve with file input modal
        const response = await fetch(REPORT_URL, { method:'POST', body: form, credentials: 'same-origin' });
        if(response.ok){
          alert("Reported! Map will refresh.");
          location.reload();
        } else {
          alert("Error reporting. Please login.");
        }
      }, 200);
    });
  } else {
    // show message to login on clicks
    map.on('click', ()=> alert("Please log in to report a location."));
  }

})();