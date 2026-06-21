Scriptname DDA_BossController extends Actor

Float Property SampleInterval = 2.0 Auto
Float Property Phase3ShoutInterval = 12.0 Auto

GlobalVariable Property DDA_DifficultyMult Auto
Bool combatActive = False
Bool phase3Active = False

Float lastPhase3ShoutTime = 0.0
Float fightDuration = 0.0
Int CurrentPhase = 0
Bool phase2FirstShout = True

Spell Property VoiceUnrelentingForce3 Auto
Shout Property UnrelentingForceShoutDraugr Auto

Actor playerRef
String difficultyFilePath = "Data/SKSE/Plugins/dda_difficulty.txt"

Event OnInit()
    playerRef = Game.GetPlayer()
EndEvent

Event OnCombatStateChanged(Actor akTarget, int aeCombatState)

    If aeCombatState == 1 && akTarget == Game.GetPlayer()
        If !combatActive
            Debug.Trace("DDA: Combat started")

            combatActive = True
            fightDuration = 0.0
            CurrentPhase = 0

            RegisterForSingleUpdate(SampleInterval)
        EndIf
    EndIf

    If aeCombatState == 0 && combatActive
        EndCombat()
    EndIf

EndEvent

Event OnUpdate()
    If combatActive
        fightDuration += SampleInterval
        SampleTelemetry()
        PollDifficultyFile()    
        UpdateDifficulty()

        If phase3Active && fightDuration - lastPhase3ShoutTime >= Phase3ShoutInterval
            DoShockwave()
            lastPhase3ShoutTime = fightDuration
        EndIf

        RegisterForSingleUpdate(SampleInterval)
    EndIf
EndEvent

Function SampleTelemetry()

    Float playerHealth = playerRef.GetActorValue("Health")
    Float bossHealth = Self.GetActorValue("Health")

    Float playerMaxHealth = playerRef.GetBaseActorValue("Health")

    Float playerHealthPct = 0.0
    If playerMaxHealth > 0
        playerHealthPct = playerHealth / playerMaxHealth
    EndIf

    String msg = "DDA Sample | Player HP: " + playerHealth + " | Boss HP: " + bossHealth + " | PlayerHP%: " + playerHealthPct + " | Time: " + fightDuration
    Debug.Trace(msg)

EndFunction

Event OnDeath(Actor akKiller)
    Debug.Trace("DDA: Boss died")
    EndCombat()
EndEvent

Function UpdateDifficulty()

    Float diff = DDA_DifficultyMult.GetValue()

    Debug.Trace("DDA Difficulty Read: " + diff)

    If diff >= 1.28 && CurrentPhase < 3
        EnterPhase3()
        return
    EndIf

    If diff >= 1.20 && CurrentPhase < 2
        EnterPhase2()
        return
    EndIf

    If diff >= 1.10 && CurrentPhase < 1
        EnterPhase1()
        return
    EndIf

EndFunction

Function EnterPhase1()
    CurrentPhase = 1
    Debug.Trace("DDA: Phase 1 - Sprint Charge")
    DoSprintCharge()
EndFunction

Function EnterPhase2()
    CurrentPhase = 2
    phase2FirstShout = True
    Debug.Trace("DDA: Phase 2 - Shockwave")
    Self.AddShout(UnrelentingForceShoutDraugr)  ; 
    DoShockwave()
EndFunction

Function EnterPhase3()
    CurrentPhase = 3
    phase3Active = True
    lastPhase3ShoutTime = fightDuration
    Debug.Trace("DDA: Phase 3 - Rage Mode")
    Self.ModActorValue("Health", 200)
    Self.ModActorValue("SpeedMult", 15)
    ; Remove AttackDamageMult — not a valid AV
EndFunction

Function DoSprintCharge()
    If playerRef && Self.IsInCombat() && !Self.IsDead()
        Debug.Trace("DDA: Phase 1 - Sprint Charge")
        ; Force re-evaluate packages to trigger charge behavior
        Self.SetActorValue("SpeedMult", Self.GetActorValue("SpeedMult") + 50)
        Self.StartCombat(playerRef)
        Self.EvaluatePackage()
        ; Reset speed after a moment (use a separate timed event or just leave boosted in phase)
    EndIf
EndFunction

Function DoShockwave()
    If playerRef && Self.IsInCombat() && !Self.IsDead()
        Debug.Trace("DDA: Phase 2 shout triggered")
        Game.ShakeCamera(Self, 0.8, 1.5)
        If phase2FirstShout
            phase2FirstShout = False
            VoiceUnrelentingForce3.Cast(Self, playerRef)
        EndIf
        Self.SetActorValue("Aggression", 3)
        Self.EvaluatePackage()
        Debug.Trace("DDA: AI reset for shout")
    EndIf
EndFunction

Function PollDifficultyFile()
    String rawValue = MiscUtil.ReadFromFile(difficultyFilePath)
    If rawValue == "" || rawValue == "none"
        Return
    EndIf
    Float newDiff = rawValue as Float
    If newDiff <= 0
        Return
    EndIf
    Float current = DDA_DifficultyMult.GetValue()
    If (newDiff - current) > 0.001 || (current - newDiff) > 0.001
        DDA_DifficultyMult.SetValue(newDiff)
        Debug.Trace("DDA: Difficulty synced from file: " + newDiff)
    EndIf
EndFunction

Function EndCombat()
    ; Waiting  briefly to confirm combat actually ended
    Utility.Wait(1.5)
    
    ; Re-check combat state before resetting everything
    If Self.IsInCombat()
        Debug.Trace("DDA: False combat end detected — ignoring")
        Return
    EndIf
    
    combatActive = False
    UnregisterForUpdate()
    If phase3Active
        Self.ModActorValue("Health", -200)
        Self.ModActorValue("SpeedMult", -15)
    EndIf
    If CurrentPhase >= 1
        Self.ModActorValue("SpeedMult", -50)
    EndIf
    phase3Active = False
    CurrentPhase = 0
    lastPhase3ShoutTime = 0.0
    phase2FirstShout = True
    Self.RemoveShout(UnrelentingForceShoutDraugr)
    Debug.Trace("DDA: Combat ended. Duration: " + fightDuration)
EndFunction