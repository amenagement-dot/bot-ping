from flask import Flask, request, jsonify

app = Flask(__name__)

def pronostic(v1_odd, v2_odd, total_over_odd, total_under_odd, total_line, h1_odd, h2_odd, h1_line, h2_line):
    # Vainqueur = favori = plus petite cote
    if v1_odd < v2_odd:
        vainqueur = f"V1 @ {v1_odd} - Favori"
        handicap = f"1 ({h1_line}) @ {h1_odd}"
    else:
        vainqueur = f"V2 @ {v2_odd} - Favori"
        handicap = f"2 ({h2_line}) @ {h2_odd}"

    # Total = le bookmaker pousse vers Over si Over < Under
    if total_over_odd < total_under_odd:
        total = f"Plus de {total_line} @ {total_over_odd}"
    else:
        total = f"Moins de {total_line} @ {total_under_odd}"

    return {"vainqueur": vainqueur, "total": total, "handicap": handicap}

@app.route("/")
def home():
    return "Bot V5 en ligne"

@app.route("/predict", methods=["POST"])
def predict():
    d = request.json
    res = pronostic(
        float(d["v1"]), float(d["v2"]),
        float(d["over"]), float(d["under"]), d["line"],
        float(d["h1_odd"]), float(d["h2_odd"]), d["h1_line"], d["h2_line"]
    )
    return jsonify(res)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
