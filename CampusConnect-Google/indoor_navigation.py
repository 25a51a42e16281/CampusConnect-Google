"""Demo campus wayfinding. No live position tracking or verified real floor plan."""
import json
from pathlib import Path
from flask import abort, jsonify, render_template
from security_access import own_visitor, officer_required, current_officer
from database import get_db_connection

MAP = Path(__file__).with_name("campus_route_map.json")

def load_map():
    return json.loads(MAP.read_text(encoding="utf-8"))

def floor_label(floor):
    n = int(floor)
    if n == 0:
        return "Ground Floor"
    suffix = "th" if 11 <= n % 100 <= 13 else {1:"st", 2:"nd", 3:"rd"}.get(n % 10,"th")
    return f"{n}{suffix} Floor"

def rooms_index(data):
    result = {}
    for key, building in data["buildings"].items():
        for floor, rooms in building["floors"].items():
            for i, (code, name) in enumerate(rooms):
                if code in result or i > 2:
                    raise ValueError("Map room codes must be unique; max three rooms per demo floor.")
                result[code] = {"code":code,"name":name,"block":key,"building":building["name"],"floor":int(floor),"floor_label":floor_label(floor),"slot":i}
    return result

def destination(department, host=""):
    data = load_map()
    index = rooms_index(data)
    # Only an explicitly mapped host can receive a private office destination.
    # Unmapped faculty meetings go to the selected department reception.
    code = data.get("faculty_rooms", {}).get(host.strip().casefold()) or data["department_rooms"].get(department)
    if code not in index:
        code = data["department_rooms"]["Administration Office"]
    return index[code]

def preview(department, language="en", host=""):
    loc = destination(department, host)
    message = {
       "en":f"Demo destination: {loc['name']}, {loc['building']}, {loc['floor_label']}, room {loc['code']}. Open your own pass status after registration for the detailed route once security approves.",
       "te":f"నమూనా గమ్యం: {loc['name']}, {loc['building']}, {loc['floor_label']}, గది {loc['code']}. భద్రతా ఆమోదం తర్వాత మీ పాస్‌లో పూర్తి మార్గాన్ని చూడండి.",
       "hi":f"डेमो गंतव्य: {loc['name']}, {loc['building']}, {loc['floor_label']}, कमरा {loc['code']}। सुरक्षा की मंजूरी के बाद अपने पास में पूरा मार्ग देखें।"
    }
    return {**loc, "floor":loc["floor_label"],"has_dedicated_location": True,
            "directions":message["en"], "guidance_text":message.get(language,message["en"])}

def public_locations():
    return [{**room,"floor":room["floor_label"],"category":"Demo destination",
             "directions":"Register and open your own approved visitor pass to view the detailed route."}
            for room in rooms_index(load_map()).values()]

def build_route(visitor):
    data = load_map()
    loc = destination(visitor["department"],visitor.get("host_name",""))
    block = data["buildings"][loc["block"]]
    gate, junction = data["gate"], data["junction_y"]
    ex, ey = block["entrance"]
    path = [gate,[gate[0],junction],[ex,junction],[ex,ey]]
    # Remove consecutive repeated points for the central building.
    path = [point for i,point in enumerate(path) if not i or point != path[i-1]]
    floor_rooms = block["floors"][str(loc["floor"])]
    rooms = [{"code":code,"name":name,"x":200+i*260,"w":235,"door":[317.5+i*260,235]} for i,(code,name) in enumerate(floor_rooms)]
    door = rooms[loc["slot"]]["door"]
    interior = [[100,310],[door[0],310],door]
    turn_en = "straight ahead" if ex == gate[0] else ("left" if ex < gate[0] else "right")
    turn_te = "నేరుగా" if ex == gate[0] else ("ఎడమ వైపు" if ex < gate[0] else "కుడి వైపు")
    turn_hi = "सीधे" if ex == gate[0] else ("बाईं ओर" if ex < gate[0] else "दाईं ओर")
    # Demo orientation: start at south gate facing north, then follow central walkway.
    direction_en = f"Follow the highlighted central walkway {turn_en} toward {loc['building']} and stop at its marked main entrance."
    direction_te = f"గుర్తించిన మధ్య దారిలో {turn_te} వెళ్లి {loc['building']} ప్రధాన ప్రవేశం వద్ద ఆగండి."
    direction_hi = f"चिह्नित मुख्य रास्ते पर {turn_hi} चलकर {loc['building']} के मुख्य प्रवेश द्वार तक जाएँ।"
    if ex != gate[0]:
        second_turn_left = (ex > gate[0] and ey < junction) or (ex < gate[0] and ey > junction)
        second_en = "left" if second_turn_left else "right"
        second_te = "ఎడమవైపు" if second_turn_left else "కుడివైపు"
        second_hi = "बाएँ" if second_turn_left else "दाएँ"
        direction_en = f"At the central walkway, turn {turn_en}. Continue to the highlighted branch for {loc['building']}, turn {second_en}, and walk to its main entrance."
        direction_te = f"మధ్య దారి వద్ద {turn_te} తిరగండి. {loc['building']} కోసం గుర్తించిన దారి వద్ద {second_te} తిరిగి ప్రధాన ప్రవేశానికి వెళ్లండి."
        direction_hi = f"मुख्य रास्ते पर {turn_hi} मुड़ें। {loc['building']} के लिए चिह्नित मोड़ पर {second_hi} मुड़कर मुख्य प्रवेश द्वार तक जाएँ।"
    voice = {
      "en":[f"From the Main Gate, face the campus and walk to the central walkway. {direction_en}",
            f"Enter {loc['building']}. " + ("Stay on the ground floor, at the entrance lobby." if loc["floor"] == 0 else f"Use the marked lift or stairs to reach floor {loc['floor']}. Stop at the floor lobby."),
            f"From the floor lobby follow the blue corridor line. Turn left at the door marked {loc['code']}. Enter {loc['name']}. Confirm the room sign."],
      "te":[f"ప్రధాన ద్వారం నుంచి క్యాంపస్ వైపు నడిచి మధ్య దారికి చేరండి. {direction_te}",
            f"{loc['building']} లోకి ప్రవేశించండి. " + ("గ్రౌండ్ ఫ్లోర్ లాబీలో ఉండండి." if loc["floor"] == 0 else f"లిఫ్ట్ లేదా మెట్ల ద్వారా {loc['floor']} వ అంతస్తు లాబీకి చేరండి."),
            f"లాబీ నుంచి నీలి గీత వెంట కారిడార్‌లో నడవండి. {loc['code']} గది ద్వారం వద్ద ఎడమవైపు తిరిగి గది పేరును నిర్ధారించుకోండి."],
      "hi":[f"मुख्य द्वार से कैंपस की ओर चलकर मुख्य रास्ते तक पहुँचें। {direction_hi}",
            f"{loc['building']} में प्रवेश करें। " + ("भूतल की लॉबी में रहें।" if loc["floor"] == 0 else f"लिफ्ट या सीढ़ियों से मंजिल {loc['floor']} की लॉबी तक पहुँचें।"),
            f"लॉबी से नीली रेखा के साथ गलियारे में चलें। {loc['code']} के दरवाजे पर बाएँ मुड़ें, कमरे का नाम जाँचें और प्रवेश करें।"]
    }
    return {"destination":loc,"buildings":data["buildings"],"gate":gate,"junction":junction,
            "path":path,"entrance":block["entrance"],"floor_rooms":rooms,"interior":interior,
            "floors":sorted((int(f) for f in block["floors"]),reverse=True),
            "instructions":voice, "status":visitor["status"],"language":visitor.get("language","en"),
            "demo":True}

def configure_indoor_navigation(app):
    @app.get("/visitor/route/<pass_code>")
    def visitor_route(pass_code):
        visitor = own_visitor(pass_code)
        if visitor["status"] not in ("Approved","Checked In"):
            abort(403, "Your visitor route is available only after approval and before checkout.")
        return render_template("visitor_route.html", visitor=visitor, route=build_route(visitor))

    @app.get("/api/visitor/route/<pass_code>")
    def visitor_route_api(pass_code):
        visitor = own_visitor(pass_code)
        if visitor["status"] not in ("Approved","Checked In"):
            abort(403)
        return jsonify(build_route(visitor))

    # Separate officer-only lookup. It does not grant visitor-pass ownership.
    def officer_visitor(visitor_id):
        if not current_officer():
            abort(403, "Security officer login required.")
        conn = get_db_connection()
        try:
            row = conn.execute(
                "SELECT id, pass_code, status, department, language, host_name, purpose FROM visitors WHERE id = ?",
                (visitor_id,),
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            abort(404)
        if row["status"] not in ("Approved", "Checked In"):
            abort(403, "The visitor must be approved and must not have checked out.")
        return dict(row)

    @app.get("/security/navigation/<int:visitor_id>")
    @officer_required
    def security_visitor_navigation(visitor_id):
        visitor = officer_visitor(visitor_id)
        return render_template("visitor_route.html", visitor=visitor, route=build_route(visitor), officer_view=True)

    @app.get("/security/navigation/<int:visitor_id>/status")
    def security_navigation_status(visitor_id):
        visitor = officer_visitor(visitor_id)
        return jsonify({"status": visitor["status"]})
