// Test mission for SUG_Forester (offline / DayZDiag). Spawns the car in main() (no player/menu needed),
// logs diagnostics with the SUGTEST prefix, then exits so the logs are flushed.
ref SUGTestRunner g_SUGTest;

class SUGTestRunner
{
	CarScript m_Car;
	CarScript m_Niva;
	CarScript m_Bare;
	CarScript m_Black;	// SUG_Forester on the black-rim wheels (SUG_Forester_Wheel_Black), for a side-by-side look
	CarScript m_NivaFull;
	CarScript m_Sedan;	// vanilla CivilianSedan, reference for the forward-direction check
	CarScript m_Rhd;	// SUG_Forester_RHD (right-hand-drive PBO), only when SUG_Forester_RHD.pbo is in @SUG_Forester\Addons

	void Start()
	{
		vector cp = "7500 0 7500";
		cp[1] = GetGame().SurfaceY(cp[0], cp[2]) + 1.0;
		Object o = GetGame().CreateObjectEx("SUG_Forester", cp, ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS);
		Print("SUGTEST: created " + o);
		Object n = GetGame().CreateObjectEx("OffroadHatchback", cp + "0 0 25", ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS);
		Class.CastTo(m_Niva, n);
		Class.CastTo(m_Bare, GetGame().CreateObjectEx("SUG_Forester", cp + "25 0 0", ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS));
		Class.CastTo(m_NivaFull, GetGame().CreateObjectEx("OffroadHatchback", cp + "25 0 25", ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS));
		if (m_NivaFull)
			m_NivaFull.OnDebugSpawn();
		Class.CastTo(m_Sedan, GetGame().CreateObjectEx("CivilianSedan", cp + "-25 0 0", ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS));
		if (m_Sedan)
			m_Sedan.OnDebugSpawn();
		// [S] black-rim wheel variant: four SUG_Forester_Wheel_Black first (they take the four wheel slots), then the body parts
		if (Class.CastTo(m_Black, GetGame().CreateObjectEx("SUG_Forester", cp + "-25 0 25", ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS)))
		{
			array<string> blackParts = {"SUG_Forester_Wheel_Black", "SUG_Forester_Wheel_Black", "SUG_Forester_Wheel_Black", "SUG_Forester_Wheel_Black",
				"SUG_Forester_Door_1_1", "SUG_Forester_Door_2_1", "SUG_Forester_Door_1_2", "SUG_Forester_Door_2_2", "SUG_Forester_Hood", "SUG_Forester_Trunk"};
			foreach (string bp: blackParts)
				m_Black.GetInventory().CreateInInventory(bp);
		}
		if (GetGame().ConfigIsExisting("CfgVehicles SUG_Forester_RHD"))
		{
			Class.CastTo(m_Rhd, GetGame().CreateObjectEx("SUG_Forester_RHD", cp + "0 0 -25", ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS));
			if (m_Rhd)
				m_Rhd.OnDebugSpawn();
			Print("SUGTEST: rhd created " + m_Rhd);
		}
		else
		{
			Print("SUGTEST: rhd PBO not loaded (no CfgVehicles SUG_Forester_RHD: SUG_Forester_RHD.pbo missing from @SUG_Forester/Addons)");
		}
		if (Class.CastTo(m_Car, o))
		{
			m_Car.OnDebugSpawn();
			dBodyActive(m_Car, ActiveState.ACTIVE);
			if (m_Niva)
				dBodyActive(m_Niva, ActiveState.ACTIVE);
			GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.Report, 5000, false);
			GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.EngineProbeStart, 1500, false);
			GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.EngineProbeRead, 4000, false);
			GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.PartSpawnProbe, 700, false);	// every loose part on the ground (admin-console spawn check)
		}
		else
		{
			Print("SUGTEST: FAILED to create SUG_Forester");
			GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.Quit, 2000, false);
		}
	}

	void MemPoint(string name)
	{
		vector v = m_Car.GetMemoryPointPos(name);
		Print("SUGTEST: mem " + name + " = " + v);
	}

	void Report()
	{
		string srcv;
		GetGame().ConfigGetText("CfgVehicles SUG_Forester AnimationSources DoorsDriver source", srcv);
		Print("SUGTEST: cfg src " + srcv + " initPhase " + GetGame().ConfigGetFloat("CfgVehicles SUG_Forester AnimationSources damper_1_1 initPhase") + " niva " + GetGame().ConfigGetFloat("CfgVehicles OffroadHatchback AnimationSources damper_1_1 initPhase"));
		CarScript car = m_Car;
		Print("SUGTEST: report for " + car.GetType());
		int n = car.GetInventory().AttachmentCount();
		Print("SUGTEST: attachments " + n);
		for (int i = 0; i < n; i++)
		{
			EntityAI att = car.GetInventory().GetAttachmentFromIndex(i);
			Print("SUGTEST: attachment " + att.GetType());
		}
		array<string> slots = {"SUGForester_DriverDoors", "SUGForester_CoDriverDoors", "SUGForester_Cargo1Doors", "SUGForester_Cargo2Doors", "SUGForester_Hood", "SUGForester_Trunk"};
		foreach (string s: slots)
			Print("SUGTEST: doorstate " + s + " = " + car.GetCarDoorsState(s));
		array<string> srcs = {"DoorsDriver", "DoorsCoDriver", "DoorsCargo1", "DoorsCargo2", "DoorsHood", "DoorsTrunk", "damper_1_1", "damper_2_1", "damper_1_2", "damper_2_2"};
		foreach (string src: srcs)
			Print("SUGTEST: phase " + src + " = " + car.GetAnimationPhase(src));
		array<string> pts = {"pos_driver", "pos_codriver", "pos_cargo1", "pos_cargo2", "wheel_1_1_axis", "wheel_2_2_axis", "wheel_1_1_damper_land", "light_left", "axis_doors_driver", "dmgZone_front", "ptcexhaust_start"};
		foreach (string pt: pts)
			MemPoint(pt);
		Print("SUGTEST: crew size " + car.CrewSize());
		Print("SUGTEST: health " + car.GetHealth("", ""));
		Print("SUGTEST: fuel " + car.GetFluidFraction(CarFluid.FUEL));
		Print("SUGTEST: pos " + car.GetPosition() + " ori " + car.GetOrientation());
		ReportChecks();
		ReportRHD();
		SeatRayProbe(m_Car, "LHD");
		SeatRayProbe(m_Rhd, "RHD");
		SeatRayProbe(m_Sedan, "SEDAN");
		ReportBlackWheels();
		SetVelocity(m_Car, "0 6 0");
		SetVelocity(m_Bare, "0 6 0");
		SetVelocity(m_Niva, "0 6 0");
		Print("SUGTEST: positions at kick forest " + m_Car.GetPosition() + " niva " + m_Niva.GetPosition());
		car.SetAnimationPhase("DoorsDriver", 1);
		car.SetAnimationPhase("DoorsHood", 1);
		car.SetAnimationPhase("DoorsTrunk", 1);
		car.SetAnimationPhase("damper_1_1", 1);
		car.SetAnimationPhase("damper_1_2", 1);
		string selbase[] = {"doors_driver", "doors_hood", "doors_trunk", "wheel_1_1", "wheel_1_2", "doors_codriver"};
		for (int q = 0; q < 6; q++)
			Print("SUGTEST: selpos BEFORE " + selbase[q] + " = " + car.GetSelectionPositionMS(selbase[q]));
		if (m_Niva)
		{
			Print("SUGTEST: NIVA phases DoorsDriver " + m_Niva.GetAnimationPhase("DoorsDriver") + " damper_1_1 " + m_Niva.GetAnimationPhase("damper_1_1") + " SeatDriver " + m_Niva.GetAnimationPhase("SeatDriver"));
			m_Niva.SetAnimationPhase("DoorsDriver", 1);
			Print("SUGTEST: NIVA pos_driver " + m_Niva.GetMemoryPointPos("pos_driver") + " pos_codriver " + m_Niva.GetMemoryPointPos("pos_codriver") + " wheel_1_1_axis " + m_Niva.GetMemoryPointPos("wheel_1_1_axis") + " damper_land " + m_Niva.GetMemoryPointPos("wheel_1_1_damper_land") + " light_left " + m_Niva.GetMemoryPointPos("light_left"));
		}
		GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.DamperProbe, 2000, false);
		GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.SpeedProbeKick, 1000, false);
		GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.SpeedProbeRead, 1700, false);
		GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.WheelProbeStep, 1100, false);	// wheel spin probe, ~0.6 s
		GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.SteerProbeKick, 2600, false);	// steering source probe (points audit section 6)
		GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.SteerProbeRead, 3400, false);
		GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.Finish, 5000, false);
	}

	// [S] Admin-console spawn check: every loose part class created on the ground 40 m from the test cars, like COT / VPP / the DayZDiag item
	// spawner do (CreateObjectEx on the surface). ok = an object came back; the config values are printed so a wrong weight/size shows in the log.
	// Same APIs as the car spawns above. Expect nothing but "ok" lines; FAIL = class missing or scope < 1 (check CfgVehicles).
	void PartSpawnProbe()
	{
		array<string> partClasses = {"SUG_Forester_Wheel", "SUG_Forester_Wheel_Ruined", "SUG_Forester_Wheel_Black", "SUG_Forester_Wheel_Black_Ruined",
			"SUG_Forester_Door_1_1", "SUG_Forester_Door_2_1", "SUG_Forester_Door_1_2", "SUG_Forester_Door_2_2", "SUG_Forester_Hood", "SUG_Forester_Trunk"};
		vector pbase = "7500 0 7500";
		int okCount = 0;
		for (int i = 0; i < partClasses.Count(); i++)
		{
			string cls = partClasses.Get(i);
			vector pp = pbase + Vector(3.0 * i, 0, 40);
			pp[1] = GetGame().SurfaceY(pp[0], pp[2]) + 0.5;
			Object po = GetGame().CreateObjectEx(cls, pp, ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS);
			if (po)
			{
				okCount++;
				Print("SUGTEST: partspawn " + cls + " ok pos " + po.GetPosition() + " cfgWeight " + GetGame().ConfigGetFloat("CfgVehicles " + cls + " weight") + " cfgScope " + GetGame().ConfigGetFloat("CfgVehicles " + cls + " scope"));
			}
			else
			{
				Print("SUGTEST: partspawn " + cls + " FAIL (CreateObjectEx returned null) exists " + GetGame().ConfigIsExisting("CfgVehicles " + cls));
			}
		}
		Print("SUGTEST: partspawn RESULT " + okCount + " of " + partClasses.Count());
	}

	// Black-rim wheels: config model + what actually sits on the car (expect 4 x SUG_Forester_Wheel_Black among the attachments)
	void ReportBlackWheels()
	{
		string mdl;
		GetGame().ConfigGetText("CfgVehicles SUG_Forester_Wheel_Black model", mdl);
		Print("SUGTEST: blackwheel cfg model " + mdl + " exists " + GetGame().ConfigIsExisting("CfgVehicles SUG_Forester_Wheel_Black"));
		if (!m_Black)
		{
			Print("SUGTEST: blackwheel FAILED to create the car");
			return;
		}
		int nb = 0;
		int na = m_Black.GetInventory().AttachmentCount();
		for (int i = 0; i < na; i++)
		{
			EntityAI att = m_Black.GetInventory().GetAttachmentFromIndex(i);
			if (att && att.GetType() == "SUG_Forester_Wheel_Black")
				nb++;
		}
		Print("SUGTEST: blackwheel attached " + nb + " of 4 (attachments total " + na + ") car pos " + m_Black.GetPosition());
	}

	// ---- 0.3 checks (one run answers the open questions; see docs/WORKSTREAMS.md) ----------------------------
	void ReportChecks()
	{
		// 1. Forward direction: where does vanilla put its FRONT wheels (wheel_1_x) and engine? Compare the Z sign
		//    with ours. Our front wheels are at z = -1.262 (real-size model; -2.26 before the scale step). If the Niva's front axle has positive Z, DayZ forward is +Z.
		Print("SUGTEST: dir FOREST dirWS " + m_Car.GetDirection() + " enginePos " + m_Car.GetEnginePos() + " wheel_1_1_axis " + m_Car.GetMemoryPointPos("wheel_1_1_axis") + " wheel_1_2_axis " + m_Car.GetMemoryPointPos("wheel_1_2_axis"));
		if (m_Niva)
		{
			string nivaPts = "";
			array<string> nivaNames = {"wheel_1_1_axis", "wheel_1_2_axis", "pos_driver", "light_left", "ptcexhaust_start"};
			foreach (string nn : nivaNames)
			{
				if (m_Niva.MemoryPointExists(nn))
					nivaPts += " " + nn + " " + m_Niva.GetMemoryPointPos(nn);
				else
					nivaPts += " " + nn + " MISSING";
			}
			Print("SUGTEST: dir NIVA dirWS " + m_Niva.GetDirection() + " enginePos " + m_Niva.GetEnginePos() + nivaPts);
		}

		// 1b. Same probe on ours and two vanilla cars: lights/axes/driver Z and X, wheel positions, crew seat 0
		//     (docs/reports/orientation.md, section 3.3 explains how to read it)
		DirProbe(m_Car, "FOREST");
		DirProbe(m_NivaFull, "NIVA");
		DirProbe(m_Sedan, "SEDAN");

		// 2. Sound addon (SUG_Forester_Sounds): engine/tyre loops patched in and every soundset exists.
		TStringArray sets = new TStringArray;
		GetGame().ConfigGetTextArray("CfgVehicles SUG_Forester Sounds soundSetsFilter", sets);
		Print("SUGTEST: sounds filter " + sets.Count() + " (0 = sound addon not loaded)");
		foreach (string ss : sets)
		{
			if (!GetGame().ConfigIsExisting("CfgSoundSets " + ss))
				Print("SUGTEST: MISSING soundset " + ss);
		}

		// 3. Proxy -> slot mapping (CfgNonAIVehicles): attached parts drawn on the body.
		array<string> proxies = {"Proxyforester_wheel", "Proxyforester_door_1_1", "Proxyforester_hood", "Proxyforester_trunk"};
		foreach (string px : proxies)
			Print("SUGTEST: nonai " + px + " " + GetGame().ConfigIsExisting("CfgNonAIVehicles " + px));

		// 4. Refuelling: refill memory point from the model, action component name and distance.
		Print("SUGTEST: refill memPoint " + m_Car.MemoryPointExists("refill") + " posWS " + m_Car.GetRefillPointPosWS() + " carPos " + m_Car.GetPosition() + " comp '" + m_Car.GetActionCompNameFuel() + "' dist " + m_Car.GetActionDistanceFuel());
	}

	// Forward-direction probe (from the orientation workstream). APIs: Car.WheelCount/WheelGetPositionLS/WheelGetDirection,
	// Transport.CrewTransform, Object.MemoryPointExists/GetMemoryPointPos/GetDirection, Car.GetEnginePos.
	void DirProbe(CarScript c, string tag)
	{
		if (!c)
			return;
		string s = "SUGTEST: dir2 " + tag + " dirWS " + c.GetDirection() + " enginePos " + c.GetEnginePos();
		array<string> pts = {"light_left", "light_right", "wheel_1_1_axis", "wheel_1_2_axis", "pos_driver", "dmgZone_front", "dmgZone_back"};
		foreach (string p : pts)
		{
			if (c.MemoryPointExists(p))
				s += " " + p + " " + c.GetMemoryPointPos(p);
			else
				s += " " + p + " MISSING";
		}
		Print(s);
		for (int i = 0; i < c.WheelCount(); i++)
		{
			vector wd = c.WheelGetDirection(i);
			Print("SUGTEST: dir2 " + tag + " wheel " + i + " posLS " + c.WheelGetPositionLS(i) + " dirWS " + wd + " dotDir " + vector.Dot(wd, c.GetDirection()));
		}
		vector m[4];
		c.CrewTransform(0, m);
		Print("SUGTEST: dir2 " + tag + " crew0 X " + m[0] + " Y " + m[1] + " Z " + m[2] + " pos " + m[3]);
	}

	// ---- right-hand-drive add-on (docs/reports/rhd.md) ------------------------------------------------------------
	// Expected for RHD: seat 0 CrewTransform pos X < 0 (car's right, model space), pos_driver X < 0 < pos_codriver X,
	// seat 0 -> SUGForester_CoDriverDoors / doors_codriver / reaches DoorsCoDriver only, seat 1 -> the left door,
	// GetSeatIndexFromDoor DoorsDriver 1 / DoorsCoDriver 0, seat_con_1_1 exists (X < 0) and canReachSeatFromDoors 1.
	// The LHD lines are the reference (seat 0 on +X, left door); both models carry seat_con_* (build_assets.py builds them
	// for both variants since commit c587141). pos_driver/pos_codriver (printed below) now stand OUTSIDE the doors at
	// ground + 0.05 m (|x| ~2.0), not on the seats (docs/reports/model.md, "Точки посадки снаружи дверей").
	// APIs: Transport.CrewTransform/GetSeatIndexFromDoor/CrewCanGetThrough/CanReachDoorsFromSeat,
	// CarScript.GetDoorInvSlotNameFromSeatPos/GetDoorSelectionNameFromSeatPos/CanReachSeatFromDoors,
	// Object.MemoryPointExists/GetMemoryPointPos/ModelToWorld.
	void ReportRHD()
	{
		SeatProbe(m_Car, "LHD");
		CrewPoseProbe(m_Car, "LHD");
		CrewPoseProbe(m_Sedan, "SEDAN");
		if (!m_Rhd)
			return;
		SeatProbe(m_Rhd, "RHD");
		CrewPoseProbe(m_Rhd, "RHD");
		DirProbe(m_Rhd, "RHD");
		m_Rhd.SetAnimationPhase("DoorsCoDriver", 1);	// open the RIGHT front door; Finish() prints who can get through
	}

	void SeatProbe(CarScript c, string tag)
	{
		if (!c)
			return;
		vector m[4];
		for (int s = 0; s < 2; s++)
		{
			c.CrewTransform(s, m);
			Print("SUGTEST: rhd " + tag + " seat " + s + " CrewTransform pos " + m[3] + " Z " + m[2] + " doorSlot " + c.GetDoorInvSlotNameFromSeatPos(s) + " doorSel " + c.GetDoorSelectionNameFromSeatPos(s) + " reachDoorsDriver " + c.CanReachDoorsFromSeat("DoorsDriver", s) + " reachDoorsCoDriver " + c.CanReachDoorsFromSeat("DoorsCoDriver", s));
		}
		Print("SUGTEST: rhd " + tag + " pos_driver " + c.GetMemoryPointPos("pos_driver") + " pos_codriver " + c.GetMemoryPointPos("pos_codriver") + " seatFromDoor DoorsDriver " + c.GetSeatIndexFromDoor("DoorsDriver") + " DoorsCoDriver " + c.GetSeatIndexFromDoor("DoorsCoDriver"));
		array<string> con = {"seat_con_1_1", "seat_con_2_1", "seat_con_1_2", "seat_con_2_2"};
		array<string> seatSel = {"seat_driver", "seat_codriver", "seat_cargo1", "seat_cargo2"};
		for (int k = 0; k < 4; k++)
		{
			if (c.MemoryPointExists(con[k]))
				Print("SUGTEST: rhd " + tag + " " + con[k] + " " + c.GetMemoryPointPos(con[k]) + " canReachSeatFromDoors(" + seatSel[k] + ") " + c.CanReachSeatFromDoors(seatSel[k], c.ModelToWorld(c.GetMemoryPointPos(con[k])), 1.0));
			else
				Print("SUGTEST: rhd " + tag + " " + con[k] + " MISSING");
		}
	}

	// [S] Матрица сидящего и точка у двери читаются отдельно через Transport.CrewTransform и CrewEntry.
	// Это источник данных для разбора выхода RHD и позы задних пассажиров. Автотест не проигрывает анимацию.
	void CrewPoseProbe(CarScript c, string tag)
	{
		if (!c)
			return;

		for (int seat = 0; seat < c.CrewSize(); seat++)
		{
			vector pose[4];
			vector entryPos;
			vector entryDir;
			c.CrewTransform(seat, pose);
			c.CrewEntry(seat, entryPos, entryDir);
			Print("SUGTEST: crewpose " + tag + " seat " + seat + " anim " + c.GetSeatAnimationType(seat)
				+ " root " + pose[3] + " up " + pose[1] + " forward " + pose[2] + " entry " + entryPos + " dir " + entryDir);
		}
	}

	// ---- get-in cursor probe (docs/reports/seatfix.md) ------------------------------------------------------------
	// The action cursor ray (ActionTargets: DayZPhysics.RaycastRVProxy, RaycastRVParams default type ObjIntersectView =
	// View Geometry, flags CollisionFlags.ALLOBJECTS) from 1.6 m above each seat_con_* point to 0.1 m above crew seat k.
	// ActionGetInTransport.ActionCondition needs CrewPositionIndex(hit component) == k. Before the seatfix every Forester ray
	// hit the body box (crew -1, name dmgzone_chassis/body; in game the cursor showed "Chassis" and no "Get in").
	// Expect: "seatray LHD|RHD seat k ... crew k ... OK" for k = 0..3; SEDAN = vanilla reference. Only hits on the car itself
	// count (door proxies are separate objects: "first" names the nearest object overall, a closed door is fine there).
	// APIs: DayZPhysics.RaycastRVProxy, RaycastRVParams, RaycastRVResult (dayzphysics.c), Transport.CrewSize/CrewTransform/
	// CrewPositionIndex (transport.c), Object.GetActionComponentName/MemoryPointExists/GetMemoryPointPos/ModelToWorld (object.c).
	void SeatRayProbe(CarScript c, string tag)
	{
		if (!c)
			return;
		array<string> rayCon = {"seat_con_1_1", "seat_con_2_1", "seat_con_1_2", "seat_con_2_2"};
		vector cm[4];
		vector rayFrom;
		vector rayTo;
		vector rayDir;
		float rayLen;
		int rayOk = 0;
		int seatCount = c.CrewSize();
		if (seatCount > 4)
			seatCount = 4;
		for (int k = 0; k < seatCount; k++)
		{
			c.CrewTransform(k, cm);
			vector seatPos = cm[3];
			rayTo = c.ModelToWorld(seatPos + "0 0.1 0");
			if (c.MemoryPointExists(rayCon[k]))
				rayFrom = c.ModelToWorld(c.GetMemoryPointPos(rayCon[k]) + "0 1.6 0");
			else
				rayFrom = c.ModelToWorld(Vector(seatPos[0] * 3.0, 1.6, seatPos[2]));
			rayDir = rayTo - rayFrom;
			rayLen = rayDir.Normalize();
			RaycastRVParams rp = new RaycastRVParams(rayFrom, rayFrom + rayDir * (rayLen + 0.5), null);
			rp.flags = CollisionFlags.ALLOBJECTS;
			array<ref RaycastRVResult> rr = new array<ref RaycastRVResult>();
			DayZPhysics.RaycastRVProxy(rp, rr);
			float carDist = 1000;
			int carComp = -1;
			float firstDist = 1000;
			string firstType = "none";
			foreach (RaycastRVResult res : rr)
			{
				if (!res.obj)
					continue;
				float d = vector.Distance(rayFrom, res.pos);
				if (d < firstDist)
				{
					firstDist = d;
					firstType = res.obj.GetType();
				}
				if (res.obj == c && d < carDist)
				{
					carDist = d;
					carComp = res.component;
				}
			}
			int crewIdx = -1;
			string compName = "";
			if (carComp >= 0)
			{
				crewIdx = c.CrewPositionIndex(carComp);
				compName = c.GetActionComponentName(carComp, "view");
			}
			string verdict = "FAIL";
			if (crewIdx == k)
			{
				verdict = "OK";
				rayOk++;
			}
			Print("SUGTEST: seatray " + tag + " seat " + k + " comp " + carComp + " crew " + crewIdx + " name '" + compName + "' dist " + carDist + " | first " + firstType + " " + firstDist + " | hits " + rr.Count() + " -> " + verdict);
		}
		Print("SUGTEST: seatray " + tag + " RESULT " + rayOk + " of " + seatCount + " seats reachable by the get-in cursor ray");
	}

	// Clean suspension test on the bare car (no wheels, so no wheel simulation overwrites the phase):
	// damper phase 0 -> wait -> 1; wheel_1_1 must move up by 0.1245 m in model Y (= travelMaxDown 0.0603 + travelMaxUp 0.0642; 0.223 before the scale step) (see docs/reports/model.md).
	void DamperProbe()
	{
		if (!m_Bare)
			return;
		m_Bare.SetAnimationPhase("damper_1_1", 0);
		GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.DamperProbe2, 1000, false);
	}

	void DamperProbe2()
	{
		Print("SUGTEST: damperprobe phase " + m_Bare.GetAnimationPhase("damper_1_1") + " wheel_1_1 " + m_Bare.GetSelectionPositionMS("wheel_1_1"));
		m_Bare.SetAnimationPhase("damper_1_1", 1);
		GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.DamperProbe3, 1000, false);
	}

	void DamperProbe3()
	{
		Print("SUGTEST: damperprobe phase " + m_Bare.GetAnimationPhase("damper_1_1") + " wheel_1_1 " + m_Bare.GetSelectionPositionMS("wheel_1_1") + " (expect Y +0.1245 vs previous line)");
	}

	// ---- needle source normalisation probes (test run 1 left these open): start the engine, read rpm; give forward speed, read speed.
	// Car.EngineStart / EngineIsOn / EngineGetRPM* / GetSpeedometer: car.c (vanilla mirror), Entity.GetAnimationPhase(string).
	void EngineProbeStart()
	{
		if (m_Car)
			m_Car.EngineStart();
	}

	void EngineProbeRead()
	{
		if (!m_Car)
			return;
		Print("SUGTEST: engineprobe on " + m_Car.EngineIsOn() + " rpm " + m_Car.EngineGetRPM() + " idle " + m_Car.EngineGetRPMIdle() + " min " + m_Car.EngineGetRPMMin() + " max " + m_Car.EngineGetRPMMax() + " redline " + m_Car.EngineGetRPMRedline() + " | phase rpm " + m_Car.GetAnimationPhase("rpm") + " coolant " + m_Car.GetAnimationPhase("coolant") + " fuel " + m_Car.GetAnimationPhase("fuel"));
	}

	void SpeedProbeKick()
	{
		if (m_Car)
			SetVelocity(m_Car, m_Car.GetDirection() * 15);	// 15 m/s = 54 km/h along the car's own forward direction
	}

	void SpeedProbeRead()
	{
		if (!m_Car)
			return;
		Print("SUGTEST: speedprobe speedometer " + m_Car.GetSpeedometer() + " km/h, phase speed " + m_Car.GetAnimationPhase("speed") + " | forward dot velocity " + vector.Dot(GetVelocity(m_Car), m_Car.GetDirection()) + " m/s");
	}

	// ---- wheel spin probe (scale workstream, step 2; docs/reports/model.md "Реальный размер, ступицы и колёса").
	// Question: what does the model.cfg source "wheelFrontLeft" measure? model.cfg now assumes RADIANS of wheel turn
	// (maxValue = 2*pi, like the Land Rover / TrailTester mods). Samples Entity.GetAnimationPhase("wheelFrontLeft")
	// (entity.c:12) every ~50 ms for ~0.55 s while the car rolls after SpeedProbeKick (15 m/s), unwraps the steps by 2*pi
	// and compares the rate with v/R (rad/s) and v/(2*pi*R) (rev/s) for the CONFIG radius, plus Car.WheelGetAngularVelocity(0)
	// (car.c:279). Read the "wheelprobe RESULT" line:
	//   rate ~ v/R          -> source = radians: maxValue=2*pi is right (wheel turns at ground speed)
	//   rate ~ v/(2*pi*R)   -> source = revolutions: set maxValue=1 back in model.cfg (WHEEL_SPIN_PERIOD)
	//   raw steps always within 0..1 or the phase never changes -> the getter does not see this engine source (look in game)
	static const float WHEEL_R_CFG = 0.3537;	// = SUG_Forester_Wheel radius in config.cpp; keep in sync
	static const int WHEEL_PROBE_N = 12;
	int m_WpI;
	int m_WpT0;
	int m_WpTPrev;
	float m_WpPrev;
	float m_WpSum;
	float m_WpSumV;

	void WheelProbeStep()
	{
		if (!m_Car)
			return;
		float ph = m_Car.GetAnimationPhase("wheelFrontLeft");
		int t = GetGame().GetTime();
		float v = vector.Dot(GetVelocity(m_Car), m_Car.GetDirection());
		if (m_WpI == 0)
		{
			m_WpT0 = t;
			m_WpSum = 0;
			m_WpSumV = 0;
		}
		else
		{
			float d = ph - m_WpPrev;
			float du = d;
			while (du < -Math.PI)
				du += Math.PI2;
			while (du > Math.PI)
				du -= Math.PI2;
			m_WpSum += du;
			m_WpSumV += v * (t - m_WpTPrev);
			Print("SUGTEST: wheelprobe " + m_WpI + " t " + (t - m_WpT0) + " ms phase " + ph + " raw step " + d + " unwrapped " + du + " v " + v + " m/s angVel(0) " + m_Car.WheelGetAngularVelocity(0));
		}
		m_WpPrev = ph;
		m_WpTPrev = t;
		m_WpI++;
		if (m_WpI <= WHEEL_PROBE_N)
		{
			GetGame().GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(this.WheelProbeStep, 50, false);
			return;
		}
		float dt = (t - m_WpT0) / 1000.0;
		if (dt <= 0)
			return;
		float vAvg = m_WpSumV / (t - m_WpT0);
		Print("SUGTEST: wheelprobe RESULT dphase/dt " + (m_WpSum / dt) + " per s over " + dt + " s; mean v " + vAvg + " m/s -> expected rad/s v/R " + (vAvg / WHEEL_R_CFG) + ", rev/s v/(2piR) " + (vAvg / (Math.PI2 * WHEEL_R_CFG)) + " (R " + WHEEL_R_CFG + ")");
	}

	// ---- steering source probe (points audit section 6: is turnFront* in radians or -1..1?) ----------------------------
	// model.cfg steering_hub_* uses source turnFrontLeft/Right with minValue/maxValue = +-1 and angle +-0.5236 (30 deg): right only
	// if the source is the normalised -1..1 steering. If it is the wheel angle in radians, the hubs turn only ~52 % of the
	// real angle (Land Rover / TrailTester use +-pi/2). APIs: Car.SetSteering(float, bool) / Car.GetSteering() (car.c:182-185),
	// Entity.GetAnimationPhase (entity.c:12, used by the other probes). No driver sits in the car, so the controller may reset
	// the value: the "steerprobe set" line prints what GetSteering() returned right after the kick. Read the "steerprobe read" line
	// at full lock: turnFront* ~ +-1 -> normalised, keep model.cfg; clearly larger (e.g. ~0.5 .. 0.6 rad = wheel angle) -> radians,
	// set minValue/maxValue = +-that range (or angle = +-pi/2 as in the reference mods). steeringwheel is the source of drivewheel
	// (7.2): its value tells the unit of the wheel animation (model.cfg minValue/maxValue -1..1).
	void SteerProbeKick()
	{
		if (!m_Car)
			return;
		m_Car.SetSteering(1.0, false);
		Print("SUGTEST: steerprobe set 1.0 -> GetSteering " + m_Car.GetSteering());
	}

	void SteerProbeRead()
	{
		if (!m_Car)
			return;
		Print("SUGTEST: steerprobe read GetSteering " + m_Car.GetSteering() + " | phase turnFrontLeft " + m_Car.GetAnimationPhase("turnFrontLeft") + " turnFrontRight " + m_Car.GetAnimationPhase("turnFrontRight") + " steeringwheel " + m_Car.GetAnimationPhase("steeringwheel") + " steering_hub_1_1 " + m_Car.GetAnimationPhase("steering_hub_1_1"));
	}

	void Finish()
	{
		Print("SUGTEST: pos after 5s " + m_Car.GetPosition() + " wheels " + m_Car.WheelCount() + " niva wheels " + m_Niva.WheelCount() + " niva pos " + m_Niva.GetPosition());
		Print("SUGTEST: BARE forester damper " + m_Bare.GetAnimationPhase("damper_1_1") + " " + m_Bare.GetAnimationPhase("damper_1_2") + " mass " + dBodyGetMass(m_Bare) + " pos " + m_Bare.GetPosition());
		Print("SUGTEST: FULL niva damper " + m_NivaFull.GetAnimationPhase("damper_1_1") + " " + m_NivaFull.GetAnimationPhase("damper_1_2") + " mass " + dBodyGetMass(m_NivaFull) + " pos " + m_NivaFull.GetPosition());
		Print("SUGTEST: damper phases forest " + m_Car.GetAnimationPhase("damper_1_1") + " " + m_Car.GetAnimationPhase("damper_1_2") + " niva " + m_Niva.GetAnimationPhase("damper_1_1") + " " + m_Niva.GetAnimationPhase("damper_1_2"));
		Print("SUGTEST: FOREST mass " + dBodyGetMass(m_Car) + " active " + dBodyIsActive(m_Car) + " speed " + GetVelocity(m_Car));
		if (m_Niva)
			Print("SUGTEST: NIVA mass " + dBodyGetMass(m_Niva) + " active " + dBodyIsActive(m_Niva) + " pos " + m_Niva.GetPosition());
		string selbase[] = {"doors_driver", "doors_hood", "doors_trunk", "wheel_1_1", "wheel_1_2", "doors_codriver"};
		for (int q = 0; q < 6; q++)
			Print("SUGTEST: selpos AFTER " + selbase[q] + " = " + m_Car.GetSelectionPositionMS(selbase[q]));
		if (m_Niva)
			Print("SUGTEST: NIVA DoorsDriver after set " + m_Niva.GetAnimationPhase("DoorsDriver"));
		Print("SUGTEST: FOREST init phases damper_2_1 " + m_Car.GetAnimationPhase("damper_2_1") + " DoorsCoDriver " + m_Car.GetAnimationPhase("DoorsCoDriver") + " HideDestroyed_1_1 " + m_Car.GetAnimationPhase("HideDestroyed_1_1"));
		Print("SUGTEST: phases after: driver " + m_Car.GetAnimationPhase("DoorsDriver") + " hood " + m_Car.GetAnimationPhase("DoorsHood") + " damper11 " + m_Car.GetAnimationPhase("damper_1_1"));
		if (m_Rhd)	// expected: right front door open -> seat 0 (driver) 1, seat 1 (co-driver, left door closed) 0
			Print("SUGTEST: rhd RHD DoorsCoDriver " + m_Rhd.GetAnimationPhase("DoorsCoDriver") + " DoorsDriver " + m_Rhd.GetAnimationPhase("DoorsDriver") + " canGetThrough seat0 " + m_Rhd.CrewCanGetThrough(0) + " seat1 " + m_Rhd.CrewCanGetThrough(1));
		// dashboard needles: the model.cfg sources rpm / speed / coolant / fuel (Entity.GetAnimationPhase(string), entity.c:12).
		// Unverified: whether this native getter accepts those engine sources (they are not config AnimationSources); the engine
		// is off here, so 0 would be expected anyway. Real check = look at the needles in game (docs/reports/model.md).
		Print("SUGTEST: needles FOREST rpm " + m_Car.GetAnimationPhase("rpm") + " speed " + m_Car.GetAnimationPhase("speed") + " coolant " + m_Car.GetAnimationPhase("coolant") + " fuel " + m_Car.GetAnimationPhase("fuel"));
		if (m_Rhd)
			Print("SUGTEST: needles RHD rpm " + m_Rhd.GetAnimationPhase("rpm") + " speed " + m_Rhd.GetAnimationPhase("speed") + " coolant " + m_Rhd.GetAnimationPhase("coolant") + " fuel " + m_Rhd.GetAnimationPhase("fuel"));
		Print("SUGTEST: DONE");
		Quit();
	}

	void Quit()
	{
		GetGame().RequestExit(0);
	}
}

void main()
{
	Print("SUGTEST: main()");
	GetGame().GetWorld().SetDate(2026, 6, 15, 12, 0);
	g_SUGTest = new SUGTestRunner();
	g_SUGTest.Start();
}

class CustomMission: MissionServer
{
	override void StartingEquipSetup(PlayerBase player, bool clothesChosen)
	{
	}
}

Mission CreateCustomMission(string path)
{
	return new CustomMission();
}
