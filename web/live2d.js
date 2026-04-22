let mouthOpenValue = 0;

function setMouthOpen(value) {
    mouthOpenValue = Math.max(0, Math.min(1, value));
}

function updateMouth() {
    console.log('Mouth open:', mouthOpenValue);
}

setInterval(updateMouth, 100);

console.log('Live2D script loaded');