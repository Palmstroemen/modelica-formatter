  Modelica.Fluid.Sources.FixedBoundary brineOut(
             redeclare package Medium  =  MediumLiquid,
                               nPorts  =  1,
                                    p  =  p_ini
                                                           ) annotation(
    Placement(transformation(origin = {20, -140}, extent = {{-100, -80}, {-60, -40}}, rotation = 180)));

  Modelica.Fluid.Pipes.StaticPipe steamDuct(
             redeclare package Medium  =  MediumLiquid,
                               length  =  0.01,
                             diameter  =  0.2,
                            height_ab  =  0
                                                           ) annotation(
    Placement(transformation(origin = {68, 40}, extent = {{-20, -20}, {20, 20}}, rotation = 90)));
