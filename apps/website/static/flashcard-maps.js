(function () {
    const ATTRIBUTION = 'Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community'
    const LABELS_URL = 'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}'
    const PICKED = '#d9480f'
    const GUESSED = '#1c7ed6'

    function blankMap(element) {
        const map = L.map(element, { worldCopyJump: true, inertia: false, maxZoom: 18 }).setView([20, 0], 2)
        L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
            attribution: ATTRIBUTION,
            maxZoom: 18,
            detectRetina: true,
        }).addTo(map)
        return map
    }

    function dot(latlng, color) {
        return L.circleMarker(latlng, { radius: 7, color: '#fff', weight: 2, fillColor: color, fillOpacity: 0.9 })
    }

    function setUpPicker(element) {
        const latitude = document.getElementById(element.dataset.latitudeInput)
        const longitude = document.getElementById(element.dataset.longitudeInput)
        const map = blankMap(element)
        let marker = null

        const show = (latlng) => {
            if (marker) marker.setLatLng(latlng)
            else marker = dot(latlng, PICKED).addTo(map)
        }
        const showInputs = () => {
            const latlng = [parseFloat(latitude.value), parseFloat(longitude.value)]
            if (latlng.every(Number.isFinite)) show(latlng)
        }

        showInputs()
        if (marker) map.setView(marker.getLatLng(), 5)
        latitude.addEventListener('input', showInputs)
        longitude.addEventListener('input', showInputs)
        map.on('click', (event) => {
            const latlng = event.latlng.wrap()
            latitude.value = latlng.lat.toFixed(4)
            longitude.value = latlng.lng.toFixed(4)
            show(latlng)
        })
    }

    function setUpGuess(element) {
        const answer = document.querySelector('[data-location-answer]')
        const details = answer.closest('details')
        const hint = document.querySelector('[data-location-hint]')
        const map = blankMap(element)
        let guess = null
        let revealed = false

        map.on('click', (event) => {
            if (revealed) return
            const latlng = event.latlng.wrap()
            if (guess) guess.setLatLng(latlng)
            else guess = dot(latlng, GUESSED).addTo(map)
        })

        details.querySelector('summary').addEventListener('click', (event) => {
            if (guess || details.open) return
            event.preventDefault()
            hint.textContent = 'Place your guess on the map first.'
        })

        details.addEventListener('toggle', () => {
            if (!details.open || revealed || !guess) return
            revealed = true

            const truth = L.latLng(parseFloat(answer.dataset.latitude), parseFloat(answer.dataset.longitude))
            const guessed = guess.getLatLng()
            dot(truth, PICKED).addTo(map)
            L.polyline([guessed, truth], { color: '#fff', weight: 2, dashArray: '4 6' }).addTo(map)
            map.fitBounds(L.latLngBounds([guessed, truth]), { padding: [40, 40], maxZoom: 8 })
        })
    }

    function setUpPlace(element) {
        const place = [parseFloat(element.dataset.latitude), parseFloat(element.dataset.longitude)]
        const map = blankMap(element).setView(place, 5, { animate: false })
        L.tileLayer(LABELS_URL, { maxZoom: 18 }).addTo(map)
        dot(place, PICKED).addTo(map)
    }

    function setUp() {
        document.querySelectorAll('[data-location-place]:not([data-ready])').forEach((element) => {
            element.dataset.ready = ''
            setUpPlace(element)
        })
        document.querySelectorAll('[data-location-picker]:not([data-ready])').forEach((element) => {
            element.dataset.ready = ''
            setUpPicker(element)
        })
        document.querySelectorAll('[data-location-guess]:not([data-ready])').forEach((element) => {
            element.dataset.ready = ''
            setUpGuess(element)
        })
    }

    document.addEventListener('DOMContentLoaded', setUp)
    document.addEventListener('htmx:load', setUp)
})()
