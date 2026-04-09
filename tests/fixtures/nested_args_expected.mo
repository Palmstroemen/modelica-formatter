  Modelica.Fluid.Sources.FixedBoundary nestedCase(
             redeclare package Medium  =  MediumLiquid,
                          startValues  =  f(a = 1, b = 2, c = g(x = 3, y = {4, 5})),
                                table  =  [1, 2; 3, 4],
                                    p  =  p_ini + max(0, min(1, ramp.y))
                                                           ) annotation(
    Placement(transformation(origin = {0, 0}, extent = {{-10, -10}, {10, 10}})));
