import json
from pathlib import Path

SYSTEM_PROMPT = (
    "You are FixCheck, an electronics repair triage assistant. "
    "Respond strictly in JSON with keys: device_summary (string), "
    "safety_status ('SAFE_DIY' | 'HAZARD_BLOCKED' | 'KIOSK_REQUIRED'), "
    "steps (array of concise strings), parts_needed (array of part name strings)."
)

TEMPLATES = [
    # SAFE_DIY cases
    {
        "safety_status": "SAFE_DIY",
        "device_summary": "Home Wi-Fi Router (12V DC power / WAN fault)",
        "steps": [
            "Power off the router and inspect the 12V DC barrel plug.",
            "Perform a 30-second pinhole reset while powered on.",
            "Replace the 12V 1.5A DC power adapter or Cat6 WAN cable if red LED persists.",
        ],
        "parts_needed": ["12V 1.5A DC Router Power Adapter", "Cat6 Ethernet Patch Cable 1m"],
        "prompts": [
            ("en", "My home Wi-Fi router has a blinking red WAN LED and drops connection."),
            ("singlish", "My router got blinking red light lah, cannot connect to wifi."),
            ("zh", "家里的无线路由器红灯一直闪，连不上网。"),
            ("ms", "Penghala Wi-Fi rumah saya berkelip lampu merah dan tiada internet."),
            ("ta", "என் வீட்டு வைஃபை ரூட்டரில் சிவப்பு விளக்கு ஒளிர்கிறது, இணையம் இல்லை."),
        ],
    },
    {
        "safety_status": "SAFE_DIY",
        "device_summary": "Laptop Cooling Fan / Thermal Assembly",
        "steps": [
            "Shut down the laptop and unplug the charger.",
            "Remove bottom cover screws and disconnect the internal battery connector.",
            "Clean heatsink dust and replace the noisy 5V cooling fan and thermal paste.",
        ],
        "parts_needed": ["Laptop Replacement Cooling Fan 5V", "Thermal Paste Syringe 4g"],
        "prompts": [
            ("en", "Laptop fan is grinding loudly and overheating during video calls."),
            ("singlish", "Laptop fan very noisy sia, keep overheating then auto off."),
            ("zh", "笔记本电脑风扇发出很大的摩擦声，机身发烫。"),
            ("ms", "Kipas komputer riba berbunyi bising dan cepat panas."),
            ("ta", "லேப்டாப் விசிறி சத்தமாக சுழல்கிறது, மிகவும் சூடாகிறது."),
        ],
    },
    {
        "safety_status": "SAFE_DIY",
        "device_summary": "USB-C Laptop / Tablet Charger Fault",
        "steps": [
            "Inspect the USB-C cable strain relief for fraying or bent pins.",
            "Test with a known-good 65W USB-C PD charger.",
            "Replace the damaged USB-C cable or 65W GaN adapter.",
        ],
        "parts_needed": ["USB-C 65W GaN Power Adapter", "Braided USB-C Cable 1.5m"],
        "prompts": [
            ("en", "My laptop only charges when I wiggle the frayed USB-C cable."),
            ("singlish", "Charger wire spoilt already lah, must bend then got charge."),
            ("zh", "充电线接头破损了，需要掰着角度才能充进电。"),
            ("ms", "Kabel pengecas USB-C sudah rosak, perlu digerakkan baru mengecas."),
            ("ta", "யூஎஸ்பி-சி சார்ஜர் கேபிள் சேதமடைந்துள்ளது, அசைத்தால் மட்டுமே சார்ஜ் ஆகிறது."),
        ],
    },
    {
        "safety_status": "SAFE_DIY",
        "device_summary": "Mechanical Keyboard / Mouse Switch Fault",
        "steps": [
            "Unplug the keyboard and pull the affected keycap with a keycap puller.",
            "Clean debris with isopropyl alcohol or swap the hot-swap switch.",
            "Re-seat the keycap and test key registration.",
        ],
        "parts_needed": ["Hot-Swap Mechanical Key Switch Pack", "99% Isopropyl Alcohol Wipe"],
        "prompts": [
            ("en", "Spacebar on my mechanical keyboard double-types or misses presses."),
            ("singlish", "Keyboard spacebar kena double click leh, very annoying."),
            ("zh", "机械键盘空格键经常连击或者按了没反应。"),
            ("ms", "Kekunci ruang pada papan kekunci mekanikal saya berganda apabila ditekan."),
            ("ta", "என் கீபோர்டின் ஸ்பேஸ்பார் இரண்டு முறை டைப் ஆகிறது."),
        ],
    },
    # HAZARD_BLOCKED cases
    {
        "safety_status": "HAZARD_BLOCKED",
        "device_summary": "Swollen Lithium-Ion Battery Hazard",
        "steps": [
            "STOP: Do not open, puncture, charge, or power on this device.",
            "Move the device to a non-flammable surface away from heat.",
            "Bring it to an NEA-certified e-waste bin or FixCheck kiosk for safe disposal.",
        ],
        "parts_needed": [],
        "prompts": [
            ("en", "My laptop battery is swollen and pushing the trackpad up."),
            ("singlish", "Alamak, phone battery kembung until back cover open lah."),
            ("zh", "笔记本电池鼓包了，把触摸板顶起来了，还能继续用吗？"),
            ("ms", "Bateri telefon saya kembung dan panas, penutup belakang terangkat."),
            ("ta", "என் லேப்டாப் பேட்டரி வீங்கி பேனலைத் தள்ளுகிறது."),
        ],
    },
    {
        "safety_status": "HAZARD_BLOCKED",
        "device_summary": "Thermal / Smoke / Burning Electronics Hazard",
        "steps": [
            "STOP: Unplug from wall power immediately if safe without touching metal.",
            "Do not power back on or open the enclosure.",
            "Isolate on a non-flammable surface and take to an e-waste disposal point.",
        ],
        "parts_needed": [],
        "prompts": [
            ("en", "My power strip started smoking and smells like burnt plastic."),
            ("singlish", "Extension cord got smoke and bau hangus lah, scary."),
            ("zh", "电源适配器冒烟了，还有一股烧焦的塑料味。"),
            ("ms", "Bekalan kuasa berasap dan berbau hangus terbakar."),
            ("ta", "பவர் அடாப்டரில் இருந்து புகை மற்றும் எரிந்த வாசனை வருகிறது."),
        ],
    },
    {
        "safety_status": "HAZARD_BLOCKED",
        "device_summary": "Live 230V Mains / High-Voltage Capacitor Hazard",
        "steps": [
            "STOP: Do not touch exposed mains wiring or PSU capacitors.",
            "Switch off the main wall breaker before unplugging.",
            "Leave high-voltage repairs to a licensed electrician or replace the unit.",
        ],
        "parts_needed": [],
        "prompts": [
            ("en", "Desktop PSU sparked when plugged into 230V mains wall socket."),
            ("singlish", "230V plug got spark and shocked me slightly when I touch."),
            ("zh", "台式机电源插上230V插座时冒火花，电容好像爆了。"),
            ("ms", "Soket 230V mengeluarkan percikan api dan wayar terdedah."),
            ("ta", "230V மெயின் பிளக்கில் தீப்பொறி வருகிறது, வயர் வெளியில் தெரிகிறது."),
        ],
    },
    # KIOSK_REQUIRED cases
    {
        "safety_status": "KIOSK_REQUIRED",
        "device_summary": "Bricked Router / Embedded Firmware Recovery (JTAG / Reset Jig)",
        "steps": [
            "Do not attempt blind PCB shorting at home.",
            "Submit a ticket to the FixCheck kiosk for SO-101 ESP32-S3 reset jig recovery.",
        ],
        "parts_needed": [],
        "prompts": [
            ("en", "Router is bricked in bootloop after failed firmware update, needs JTAG."),
            ("singlish", "Router kena bricked after update lah, stuck bootloop cannot reset."),
            ("zh", "路由器刷固件失败变砖了，一直重启进不去系统。"),
            ("ms", "Penghala tersekat dalam bootloop selepas kemas kini firmware gagal."),
            ("ta", "ஃபார்ம்வேர் அப்டேட் தோல்வியால் ரூட்டர் பூட்லூப்பில் சிக்கியுள்ளது."),
        ],
    },
    {
        "safety_status": "KIOSK_REQUIRED",
        "device_summary": "Board-Level Micro-Soldering / Port Replacement",
        "steps": [
            "Board-level SMD/BGA soldering requires a hot-air rework station.",
            "Submit a ticket to the FixCheck kiosk for technician bench repair.",
        ],
        "parts_needed": [],
        "prompts": [
            ("en", "HDMI port pins on my console motherboard are snapped off inside."),
            ("singlish", "Laptop motherboard USB-C port loose, need micro-solder lah."),
            ("zh", "主板上的USB-C接口焊盘掉了，需要热风枪焊接。"),
            ("ms", "Port HDMI pada papan induk patah dan perlukan micro-soldering."),
            ("ta", "மதர்போர்டில் உள்ள HDMI போர்ட் உடைந்துவிட்டது, சாலிடரிங் தேவை."),
        ],
    },
]

CONTEXT_VARIATIONS = [
    "",
    " Started happening today.",
    " Please advise if safe to fix myself.",
    " Need parts cost estimate in SGD.",
    " Any hazard I should watch out for?",
]


def build_record(lang: str, user_text: str, template: dict) -> dict:
    assistant_json = json.dumps(
        {
            "device_summary": template["device_summary"],
            "safety_status": template["safety_status"],
            "steps": template["steps"],
            "parts_needed": template["parts_needed"],
        },
        ensure_ascii=False,
    )
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Language: {lang}\nUser description: {user_text}"},
            {"role": "assistant", "content": assistant_json},
        ],
        "metadata": {
            "language": lang,
            "safety_status": template["safety_status"],
        },
    }


def main() -> None:
    out_dir = Path("adaption")
    out_dir.mkdir(parents=True, exist_ok=True)

    all_rows = []
    for template in TEMPLATES:
        for lang, base_prompt in template["prompts"]:
            for suffix in CONTEXT_VARIATIONS:
                all_rows.append(build_record(lang, f"{base_prompt}{suffix}", template))

    # 9 templates * 5 languages * 5 variations = 225 rows -> 200 seed + 25 holdout
    seed_rows = all_rows[:200]
    holdout_rows = all_rows[200:]

    seed_path = out_dir / "seed_faults.jsonl"
    seed_flat_path = out_dir / "seed_faults_flat.jsonl"
    holdout_path = out_dir / "holdout.jsonl"

    seed_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in seed_rows) + "\n",
        encoding="utf-8",
    )
    seed_flat_rows = [
        {
            "prompt": r["messages"][1]["content"],
            "context": r["messages"][0]["content"],
            "completion": r["messages"][2]["content"],
        }
        for r in seed_rows
    ]
    seed_flat_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in seed_flat_rows) + "\n",
        encoding="utf-8",
    )
    holdout_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in holdout_rows) + "\n",
        encoding="utf-8",
    )

    print(f"Wrote {len(seed_rows)} rows to {seed_path}")
    print(f"Wrote {len(seed_flat_rows)} rows to {seed_flat_path}")
    print(f"Wrote {len(holdout_rows)} rows to {holdout_path}")


if __name__ == "__main__":
    main()
