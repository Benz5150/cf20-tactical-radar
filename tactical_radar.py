import sys
import time
import math
import random
import threading
import asyncio
import pygame
from bleak import BleakScanner

pygame.init()

SCREEN_WIDTH = 950
SCREEN_HEIGHT = 800
CENTER = (475, 400)
MAX_RADIUS = 330
LOG_FILE = "tactical_ble_intel.txt"

devices = {}
whitelist = set()
log_coordinates = []
devices_lock = threading.Lock()

def log_threat(mac, name, threat_type, rssi, meters):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] ALERT: {threat_type} | MAC: {mac} | RSSI: {rssi}dBm | EST_DIST: {meters}m | SIG: {name}\n"
    try:
        with open(LOG_FILE, "a") as f:
            f.write(log_line)
    except Exception as e:
        print(f"File Write Failure: {e}")

async def run_ble_scanner():
    TRACKER_KEYWORDS = ["airtag", "tile", "smarttag", "beacon", "track", "fob", "key"]
    logged_threats = set()
    while True:
        try:
            scanner = BleakScanner()
            discovered = await scanner.discover(timeout=2.5)
            current_time = time.time()
            for dev in discovered:
                mac = dev.address
                with devices_lock:
                    if mac in whitelist: continue
                name = dev.name if dev.name else "UNKNOWN_DEVICE"
                rssi = dev.rssi
                try:
                    distance_meters = round(10 ** ((-59 - rssi) / (10 * 2.5)), 1)
                except Exception:
                    distance_meters = 99.0
                threat_level = "LOW"
                if rssi > -65: threat_level = "GUARD_PROXIMITY"
                if any(k in name.lower() for k in TRACKER_KEYWORDS): threat_level = "CRITICAL_TRACKER"
                if threat_level in ["GUARD_PROXIMITY", "CRITICAL_TRACKER"]:
                    threat_key = f"{mac}_{threat_level}"
                    if threat_key not in logged_threats:
                        log_threat(mac, name, threat_level, rssi, distance_meters)
                        logged_threats.add(threat_key)
                with devices_lock:
                    devices[mac] = {"name": name, "rssi": rssi, "meters": distance_meters, "threat": threat_level, "last_seen": current_time}
        except Exception:
            await asyncio.sleep(2)

def main():
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("TOUGHBOOK CF-20 TACTICAL INTERACTIVE RADAR")
    clock = pygame.time.Clock()
    threading.Thread(target=lambda: asyncio.run(run_ble_scanner()), daemon=True).start()
    sweep_angle = 0
    font = pygame.font.SysFont("Courier", 13, bold=True)
    title_font = pygame.font.SysFont("Courier", 15, bold=True)
    global log_coordinates

    while True:
        current_time = time.time()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = event.pos
                for rect, target_mac in log_coordinates:
                    if rect.collidepoint(mx, my):
                        with devices_lock:
                            whitelist.add(target_mac)
                            if target_mac in devices: del devices[target_mac]
                        break
        screen.fill((3, 12, 3))
        sweep_angle = (sweep_angle + 4) % 360
        sweep_rad = math.radians(sweep_angle)
        for r in [MAX_RADIUS, MAX_RADIUS*0.66, MAX_RADIUS*0.33]:
            pygame.draw.circle(screen, (0, 60, 0), CENTER, int(r), 1)
        pygame.draw.line(screen, (0, 40, 0), (CENTER-MAX_RADIUS, CENTER), (CENTER+MAX_RADIUS, CENTER), 1)
        pygame.draw.line(screen, (0, 40, 0), (CENTER, CENTER-MAX_RADIUS), (CENTER, CENTER+MAX_RADIUS), 1)
        sx = CENTER + int(MAX_RADIUS * math.cos(sweep_rad))
        sy = CENTER + int(MAX_RADIUS * math.sin(sweep_rad))
        pygame.draw.line(screen, (0, 160, 0), CENTER, (sx, sy), 2)
        screen.blit(title_font.render(f"📡 TOUGHBOOK INTERACTIVE RADAR | WHITELISTED: {len(whitelist)}", True, (0, 240, 0)), (25, 20))
        y_offset = 55
        new_log_coordinates = []
        with devices_lock:
            active_targets = list(devices.items())
        for mac, info in active_targets:
            age = current_time - info["last_seen"]
            if age > 45: continue
            norm_rssi = max(-95, min(-30, info["rssi"]))
            distance_pct = (norm_rssi + 30) / -65
            pixel_dist = distance_pct * MAX_RADIUS
            random.seed(sum(ord(char) for char in mac))
            angle = random.uniform(0, 2 * math.pi)
            bx = CENTER + int(pixel_dist * math.cos(angle))
            by = CENTER + int(pixel_dist * math.sin(angle))
            fade = max(40, min(255, int(255 * (1 - (age / 45)))))
            if info["threat"] == "CRITICAL_TRACKER":
                color = (255, 0, 0)
                pygame.draw.circle(screen, color, (bx, by), 8)
                pygame.draw.circle(screen, color, (bx, by), 15, 1)
            elif info["threat"] == "GUARD_PROXIMITY":
                color = (255, 130, 0)
                pygame.draw.rect(screen, color, (bx-5, by-5, 10, 10))
            else:
                color = (0, fade, fade)
                pygame.draw.circle(screen, color, (bx, by), 5)
            if y_offset < SCREEN_HEIGHT - 40:
                log_line = f"[{info['threat'][:4]}] DIS:{info['meters']}m | {mac} | {info['name'][:12]}"
                text_surface = font.render(log_line, True, color)
                text_rect = screen.blit(text_surface, (25, y_offset))
                new_log_coordinates.append((text_rect, mac))
                y_offset += 20
        log_coordinates = new_log_coordinates
        pygame.display.flip()
        clock.tick(25)

if __name__ == "__main__":
    main()
