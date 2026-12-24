/* Optional extra: clicking a command selects it, and copies it where the
   browser allows that. Written for JavaScript as it was in 2010. */
window.onload = function () {
    var tags = ["input", "textarea"], boxes, i, j;
    function copy() {
        this.select();
        try { document.execCommand("copy"); } catch (e) { /* Firefox 3.6 */ }
    }
    for (i = 0; i < tags.length; i++) {
        boxes = document.getElementsByTagName(tags[i]);
        for (j = 0; j < boxes.length; j++) {
            if (boxes[j].className === "command") {
                boxes[j].onclick = copy;
            }
        }
    }
};
