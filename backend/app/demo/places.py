"""Approximate centres of areas around Delhi, usable as simulated start points."""

PLACES = {
    "Bahadurgarh": (28.6920, 76.9240),
    "Ballabgarh": (28.3400, 77.3250),
    "Chandni Chowk": (28.6506, 77.2303),
    "Civil Lines": (28.6810, 77.2230),
    "Dwarka": (28.5811, 77.0570),
    "Faridabad": (28.4089, 77.3178),
    "Ghaziabad": (28.6692, 77.4538),
    "Greater Noida": (28.4744, 77.5040),
    "Gurugram": (28.4595, 77.0266),
    "Hauz Khas": (28.5494, 77.2001),
    "Indirapuram": (28.6460, 77.3690),
    "Janakpuri": (28.6219, 77.0878),
    "Karol Bagh": (28.6519, 77.1909),
    "Lajpat Nagar": (28.5677, 77.2433),
    "Laxmi Nagar": (28.6304, 77.2773),
    "Manesar": (28.3540, 76.9440),
    "Mayur Vihar": (28.6090, 77.2950),
    "Mehrauli": (28.5160, 77.1780),
    "Model Town": (28.7160, 77.1910),
    "Najafgarh": (28.6090, 76.9800),
    "Narela": (28.8527, 77.0929),
    "Nehru Place": (28.5494, 77.2517),
    "Noida": (28.5700, 77.3260),
    "Okhla": (28.5610, 77.2910),
    "Paschim Vihar": (28.6690, 77.0910),
    "Pitampura": (28.6990, 77.1384),
    "Punjabi Bagh": (28.6683, 77.1333),
    "Rohini": (28.7041, 77.1025),
    "Saket": (28.5245, 77.2066),
    "Shahdara": (28.6735, 77.2890),
    "Sonipat": (28.9931, 77.0151),
    "Vasant Kunj": (28.5293, 77.1539),
}


def parse_place(text: str) -> tuple[float, float]:
    """An area name from PLACES, or "latitude, longitude" as copied from a map."""
    wanted = " ".join(text.split()).lower()
    for name, point in PLACES.items():
        if name.lower() == wanted:
            return point
    try:
        lat, lng = (float(part) for part in text.split(","))
    except ValueError:
        raise ValueError(
            f"Unknown location '{text.strip()}'. Use latitude, longitude (28.61, 77.20) "
            f"or one of: {', '.join(PLACES)}."
        ) from None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):  # also refuses nan
        raise ValueError("Latitude must be -90 to 90 and longitude -180 to 180.")
    return lat, lng
