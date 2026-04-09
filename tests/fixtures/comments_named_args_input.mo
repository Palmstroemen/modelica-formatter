  Modelica.Fluid.Sources.FixedBoundary hi(
              redeclare package Medium  =  MediumLiquid,   // medium
                         nPorts  =  1,                     // number of ports
                              p  =  p_ini + 5e4            // pressure setpoint
                                                     ) annotation(
    Placement(transformation(origin = {-70, 50}, extent = {{-10, -10}, {10, 10}})));
