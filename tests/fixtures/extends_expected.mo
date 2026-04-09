model DemoExtends
  extends ClaRa.Basics.ControlVolumes.FluidVolumes.VolumeVLE_L2(
             redeclare package Medium  =  MediumLiquid,
                          useHomotopy  =  true,
                               nPorts  =  2
                                                           ) annotation(
    Placement(transformation(extent = {{-10, -10}, {10, 10}})));
end DemoExtends;
