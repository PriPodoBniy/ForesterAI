// SUG_Forester play mission for DayZDiag offline: the player spawns on foot, a SUG_Forester stands in front
// (nose towards the player), the right-hand-drive one to the right of it when the RHD add-on is loaded.
// No hive / central economy: no loot, no infected (lighter on a weak PC). Everything here runs in the
// offline process, which is server and client at once [S+C]. Start: forester-mod\scripts\play_local.ps1

vector SUGPlay_Pos()
{
	return "7500 0 7490";   // player; the cars are placed ahead along +Z (same area the autotest uses)
}

vector SUGPlay_OnGround(vector p)
{
	p[1] = GetGame().SurfaceY(p[0], p[2]);
	return p;
}

CarScript SUGPlay_SpawnCar(string type, vector pos, float yaw)
{
	CarScript car;
	if (!Class.CastTo(car, GetGame().CreateObjectEx(type, SUGPlay_OnGround(pos), ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS)))
	{
		Print("SUGPLAY: cannot create " + type);
		return null;
	}
	car.SetOrientation(Vector(yaw, 0, 0));
	car.OnDebugSpawn();   // vanilla debug fill: wheels, doors, battery, radiator, plug, lights, fuel and fluids
	Print("SUGPLAY: spawned " + type + " at " + car.GetPosition());
	return car;
}

// main() runs once the world is loaded (the autotest creates its cars here too)
void main()
{
	GetGame().GetWorld().SetDate(2026, 6, 15, 12, 0);
	vector p = SUGPlay_Pos();

	SUGPlay_SpawnCar("SUG_Forester", p + "0 0 8", 180);
	if (GetGame().ConfigIsExisting("CfgVehicles SUG_Forester_RHD"))	// SUG_Forester_RHD.pbo, same mod folder
		SUGPlay_SpawnCar("SUG_Forester_RHD", p + "5 0 8", 180);

	PlayerBase player;
	if (Class.CastTo(player, GetGame().CreatePlayer(null, GetGame().CreateRandomPlayer(), SUGPlay_OnGround(p), 0, "NONE")))
	{
		player.SetDirection("0 0 1");
		player.GetInventory().CreateInInventory("TShirt_Grey");
		player.GetInventory().CreateInInventory("Jeans_Blue");
		player.GetInventory().CreateInInventory("AthleticShoes_Black");
		GetGame().SelectPlayer(null, player);
		Print("SUGPLAY: player at " + player.GetPosition());
	}
	else
	{
		Print("SUGPLAY: cannot create the player");
	}
}

// MissionGameplay, not MissionServer: the HUD, inventory, action prompts and post-process (colours) live in MissionGameplay,
// which has single-player branches (!IsMultiplayer) for offline development runs. With MissionServer the game ran
// without any interface and grey.
class CustomMission: MissionGameplay
{
}

Mission CreateCustomMission(string path)
{
	return new CustomMission();
}
