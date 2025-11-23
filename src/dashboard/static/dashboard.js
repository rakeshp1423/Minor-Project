// dashboard.js - fetches data and updates UI
async function fetchStats() {
  try {
    const res = await fetch('/api/stats');
    const data = await res.json();
    document.getElementById('cameraStatus').innerText = data.face_detected === null ? 'Unknown' : (data.face_detected ? 'Present' : 'Missing');
    document.getElementById('micStatus').innerText = 'Monitoring';
    document.getElementById('faceStatus').innerText = data.current_activity || 'Idle';
    document.getElementById('cheatProb').innerText = data.cheating_probability + '%';
    document.getElementById('lastAlert').innerText = data.last_alert || '—';
    document.getElementById('totalViolations').innerText = data.total_violations || 0;
  } catch (e) {
    console.error('Failed to fetch stats', e);
  }
}

let timelineChart = null;
function createOrUpdateTimeline(labels, values) {
  const ctx = document.getElementById('timelineChart').getContext('2d');
  if (!timelineChart) {
    timelineChart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: labels,
        datasets: [{
          label: 'Severity',
          data: values,
          borderColor: 'rgb(220,53,69)',
          backgroundColor: 'rgba(220,53,69,0.2)',
          tension: 0.3
        }]
      },
      options: {
        responsive: true,
        scales: {
          x: { display: true },
          y: { beginAtZero: true, suggestedMax: 5 }
        }
      }
    });
  } else {
    timelineChart.data.labels = labels;
    timelineChart.data.datasets[0].data = values;
    timelineChart.update();
  }
}

async function fetchViolations() {
  try {
    const res = await fetch('/api/violations');
    const violations = await res.json();
    const list = document.getElementById('violationsList');
    list.innerHTML = '';

    const labels = [];
    const severities = [];

    violations.forEach(v => {
      const item = document.createElement('div');
      item.className = 'list-group-item';
      const t = document.createElement('div');
      t.innerHTML = `<strong>${v.type}</strong> <small class="text-muted">${v.timestamp}</small>`;
      item.appendChild(t);

      if (v.image_path) {
        const img = document.createElement('img');
        img.src = v.image_path;
        img.style.maxWidth = '220px';
        img.className = 'mt-2 border';
        item.appendChild(img);
      }

      if (v.metadata) {
        const pre = document.createElement('pre');
        pre.className = 'small mt-2';
        pre.textContent = JSON.stringify(v.metadata, null, 2);
        item.appendChild(pre);
      }

      list.appendChild(item);

      // chart data
      labels.push(v.timestamp);
      // map severity by type (simple)
      const sevMap = { 'FACE_DISAPPEARED': 1, 'GAZE_AWAY': 2, 'MOUTH_MOVING': 3, 'AUDIO_DETECTED': 3, 'MULTIPLE_FACES': 4, 'OBJECT_DETECTED': 5 };
      severities.push(sevMap[v.type] || 1);
    });

    createOrUpdateTimeline(labels, severities);
  } catch (e) {
    console.error('Failed to fetch violations', e);
  }
}

async function fetchReports() {
  try {
    const res = await fetch('/api/reports');
    const reports = await res.json();
    const list = document.getElementById('reportsList');
    list.innerHTML = '';
    reports.forEach(r => {
      const li = document.createElement('li');
      li.className = 'list-group-item d-flex justify-content-between align-items-center';
      const name = document.createElement('span');
      name.textContent = r.name;
      const link = document.createElement('a');
      // use served URL if provided, otherwise fallback to filesystem path
      link.href = r.url || r.path || '#';
      link.target = '_blank';
      link.className = 'btn btn-sm btn-outline-secondary';
      link.textContent = 'Open';
      li.appendChild(name);
      li.appendChild(link);
      list.appendChild(li);
    });
  } catch (e) {
    console.error('Failed to fetch reports', e);
  }
}

document.getElementById('refreshBtn').addEventListener('click', () => {
  fetchStats();
  fetchViolations();
  fetchReports();
});

document.getElementById('clearViolations').addEventListener('click', async () => {
  if (!confirm('Clear all violations?')) return;
  await fetch('/api/violations/clear', { method: 'POST' });
  fetchViolations();
  fetchStats();
});

document.getElementById('genReport').addEventListener('click', async () => {
  const resp = await fetch('/api/generate_report', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}) });
  const data = await resp.json();
  if (data.ok) {
    alert('Report generated: ' + data.report_path);
    fetchReports();
  } else {
    alert('Report generation failed: ' + (data.error || 'unknown'));
  }
});

// Initial load
fetchStats();
fetchViolations();
fetchReports();

// Poll for updates periodically
setInterval(fetchStats, 3000);
setInterval(fetchViolations, 5000);