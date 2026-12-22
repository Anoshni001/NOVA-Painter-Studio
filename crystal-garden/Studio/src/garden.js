
const lineIcons={
 Collapse:'M4 6h16M4 12h16M4 18h16',
 Generate:'M10 3l2.6 6.4L19 12l-6.4 2.6L10 21l-2.6-6.4L1 12l6.4-2.6ZM19 2v6m-3-3h6M19 16v5m-2.5-2.5h5',
 Transformation:'M3 12a9 9 0 0 1 15-6l2 2m0-5v5h-5M21 12a9 9 0 0 1-15 6l-2-2m0 5v-5h5',
 Editing:'M4 15L16 3q1-1 2 0l3 3q1 1 0 2L9 20l-6 1ZM14 5l5 5M4 15l5 5',
 Enhancement:'M5 4h14q2 0 2 2v13q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM8 16l8-8m-6 0h6v6',
 'Face Studio':'M4 8V4h4m8 0h4v4M4 16v4h4m8 0h4v-4M9 9v2m6-2v2m-6 4q3 3 6 0',
 Gallery:'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM3 17l5-5 3 3 5-6 5 6M8 8h.2',
 History:'M3 11a9 9 0 1 1 2 7M3 5v6h5m4-4v6l4 2',
 'Model Studio':'M2 7l10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5',
 Settings:'M4 6h4m4 0h8M4 12h10m4 0h2M4 18h2m4 0h10M12 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M10 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 'Help & Guide':'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3q-1 .5-1 2m0 3h.1',
 About:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 7h.1M11 11h1v6m-1 0h2'
}
for(const b of $('nav').querySelectorAll(':scope>button')){
 b.querySelector('i').innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.85" fill="none"><path d="'+lineIcons[b.title]+'"/></svg>'
}
$('theme').title='Switch Crystal Garden / Emerald Night'
$('theme').ariaLabel='Switch light or dark theme'
$('nav').ariaLabel='Studio workspaces'


