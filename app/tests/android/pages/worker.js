// Fetches what Shield stops, in the name of the page.
addEventListener('install', e => skipWaiting())
addEventListener('activate', e => e.waitUntil(clients.claim()))
addEventListener('fetch', e => {
  if (e.request.url.endsWith('through-worker')) e.respondWith(fetch('http://ads.localhost:8402/head').then(r => r.text()).then(t => new Response(t.length ? 'came' : 'empty'), x => new Response('stopped')))
})
