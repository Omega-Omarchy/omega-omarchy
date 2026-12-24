"""Pure pose selection; animation never advances simulation randomness."""

MOBS = frozenset({"cache-gremlin", "packet-wasp", "lint-launcher", "garden-glitch",
                  "void-orbiter", "justice-signaler", "consensus-crier", "detractabot",
                  "cow", "llama", "goliath-fragment", "firewall-sentinel", "linker-drone"})

# Reviewed sheet orientations. Direction belongs to the actor, not the pose:
# every frame in a sheet shares the same source-facing convention.
SOURCE_FACING = {mob: (1 if mob in {"detractabot", "cow", "llama"} else -1) for mob in MOBS}
SIGN_MOBS = frozenset({"justice-signaler", "detractabot"})


def _firing(extra):
    if "attack_state" in extra:
        return extra["attack_state"] in {"windup", "active"}
    behavior = str(extra.get("behavior") or "jump")
    cooldown = int(extra.get("cooldown") or 0)
    return (behavior == "shoot" and 68 < cooldown <= 82
            or behavior == "fly-shoot" and 54 < cooldown <= 68)


def mob_facing(variant, extra=None):
    """Face travel normally and the actual target during a shot or assist."""
    extra = extra or {}
    attacking = (int(extra.get("assist_animation_ticks") or 0) > 0
                 if extra.get("companion") else _firing(extra))
    direction = extra.get("attack_facing") if attacking else None
    direction = direction or extra.get("dir") or SOURCE_FACING.get(variant, -1)
    return 1 if direction > 0 else -1


def mob_flip(variant, facing):
    """Signs have baked reverse views; other mobs use a cached runtime flip."""
    return variant not in SIGN_MOBS and facing != SOURCE_FACING.get(variant, -1)


def mob_tilt(variant, extra):
    """Garden's charge lean, before the source-facing sprite is mirrored.

    Four authored angles keep transformed-frame caching small. Rotation uses
    the body center, so leaning does not lift the collision body off its art.
    """
    if variant != "garden-glitch" or extra.get("converted") or extra.get("in_combat"):
        return 0
    state = extra.get("attack_state")
    if state == "windup":
        elapsed = extra.get("attack_duration", 30) - extra.get("attack_ticks", 0)
        return min(45, (elapsed // 6) * 15)
    if state == "active":
        return 45
    if state == "recover":
        return max(0, 45 - ((100 - extra.get("attack_ticks", 0)) // 4) * 15)
    return 0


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
    state = extra.get("attack_state")
    if not extra.get("converted") and tick < int(extra.get("hit_react_until") or 0):
        return 2
    if variant == "garden-glitch" and state in {"windup", "active", "recover"}:
        return ((1, 3, 2, 3) if state == "active" else (0, 1, 0, 2))[(tick // 5) % 4]
    if state == "windup":
        elapsed = int(extra.get("attack_duration", 1)) - int(extra.get("attack_ticks", 0))
        if variant in {"goliath-fragment", "void-orbiter"}:
            return min(3, elapsed * 4 // max(1, int(extra.get("attack_duration", 1))))
        return (2 if variant == "cache-gremlin" else 1) if elapsed * 3 >= int(extra.get("attack_duration", 1)) else 0
    if state == "active":
        return 3
    if state == "recover" and variant != "packet-wasp":
        return 1 if int(extra.get("attack_ticks") or 0) % 12 >= 6 else 0
    behavior = str(extra.get("behavior") or "jump")
    if (_firing(extra)
            or behavior == "jump" and float(extra.get("offset_y") or 0) < -1):
        return 3
    phase = int(float(extra.get("home") or 0) * 7)
    return (0, 1, 0, 2)[((tick + phase) // (5 if "fly" in behavior else 10)) % 4]


def mob_rel(variant, tick, *, converted=False, extra=None, acting=None, facing=None):
    pose = mob_pose(variant, tick, extra=extra, acting=acting)
    suffix = "-converted" if converted else ""
    facing = mob_facing(variant, extra) if facing is None else facing
    reverse = (f"-{'right' if facing > 0 else 'left'}"
               if variant in SIGN_MOBS and facing != SOURCE_FACING[variant] else "")
    return f"enemies/{variant}{suffix}{f'-frame-{pose}' if pose is not None else ''}{reverse}.png"
