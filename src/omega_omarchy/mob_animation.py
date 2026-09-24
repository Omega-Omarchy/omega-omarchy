"""Pure pose selection; animation never advances simulation randomness."""

MOBS = frozenset({"cache-gremlin", "packet-wasp", "lint-launcher", "garden-glitch",
                  "void-orbiter", "justice-signaler", "consensus-crier", "detractabot",
                  "cow", "llama", "goliath-fragment"})


def mob_pose(variant, tick, *, extra=None, acting=None):
    """Four authored poses. RPG actors hold still outside their own action."""
    if variant not in MOBS:
        return None
    if acting is not None:
        return (3 if (tick // 6) % 2 == 0 else 1) if acting else 0
    extra = extra or {}
    if extra.get("companion"):
        # Recruits retain their old enemy offset/cooldown in saves. Those stale
        # values must not pin a walking ally to its old jump or firing pose.
        if int(extra.get("assist_animation_ticks") or 0) > 0:
            return 3
        phase = int(float(extra.get("home") or 0) * 7)
        return (0, 1, 0, 2)[((tick + phase) // 10) % 4]
    behavior = str(extra.get("behavior") or "jump")
    cooldown = int(extra.get("cooldown") or 0)
    if (behavior == "shoot" and 68 < cooldown <= 82
            or behavior == "fly-shoot" and 54 < cooldown <= 68
            or behavior == "jump" and float(extra.get("offset_y") or 0) < -1):
        return 3
    phase = int(float(extra.get("home") or 0) * 7)
    return (0, 1, 0, 2)[((tick + phase) // (5 if "fly" in behavior else 10)) % 4]


def mob_rel(variant, tick, *, converted=False, extra=None, acting=None):
    pose = mob_pose(variant, tick, extra=extra, acting=acting)
    suffix = "-converted" if converted else ""
    return f"enemies/{variant}{suffix}{f'-frame-{pose}' if pose is not None else ''}.png"
