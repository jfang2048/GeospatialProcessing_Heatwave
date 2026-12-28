// Advance one day at a time so pausing never interrupts a queued Plotly animation.
const map = document.getElementById('{plot_id}');
const steps = map.layout.sliders[0].steps;
let timer;

function pause() {
    clearInterval(timer);
}

function advance() {
    const next = map._fullLayout.sliders[0].active + 1;
    if (next === steps.length) return pause();
    Plotly.animate(map, ...steps[next].args);
}

map.on('plotly_sliderstart', pause);
map.on('plotly_buttonclicked', ({button}) => {
    pause();
    if (button.label === '↤') Plotly.animate(map, ...steps[0].args);
    if (button.label === '▶') {
        if (map._fullLayout.sliders[0].active === steps.length - 1)
            Plotly.animate(map, ...steps[0].args);
        timer = setInterval(advance, 420);
    }
});
