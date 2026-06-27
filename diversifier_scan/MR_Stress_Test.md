# Stress Test — EURUSD / USDCHF / USDJPY MR strategies

## EURUSD.a  (LONG, 2R, base stop 1.5ATR, hold 24h)

**[1] Cost stress**
```
 cost     n    win%   exp(R)   total   PF
  1.0x   200   48.5%   +0.209   +41.9  1.40
  1.5x   200   48.0%   +0.176   +35.2  1.32
  2.0x   200   48.0%   +0.142   +28.5  1.25
  3.0x   200   47.0%   +0.076   +15.1  1.13
```

**[2] Fill-delay stress**
```
 delay    n    win%   exp(R)   total   PF
 +0bar   200   48.5%   +0.209   +41.9  1.40
 +1bar   188   44.1%   +0.110   +20.7  1.19
 +2bar   179   45.3%   +0.129   +23.1  1.23
```

**[3] Parameter plateau** (expectancy R; want a green field, not one hotspot)
```
 stop1.0 hold12: thr2= -0.040  thr3= +0.024  thr4= +0.068
 stop1.0 hold24: thr2= -0.066  thr3= +0.040  thr4= +0.158
 stop1.0 hold48: thr2= -0.079  thr3= +0.015  thr4= +0.136
 stop1.5 hold12: thr2= -0.010  thr3= +0.081  thr4= +0.110
 stop1.5 hold24: thr2= +0.021  thr3= +0.209  thr4= +0.231
 stop1.5 hold48: thr2= +0.016  thr3= +0.179  thr4= +0.188
 stop2.0 hold12: thr2= +0.001  thr3= +0.058  thr4= +0.111
 stop2.0 hold24: thr2= +0.077  thr3= +0.078  thr4= +0.223
 stop2.0 hold48: thr2= +0.027  thr3= +0.092  thr4= +0.219
 -> positive cells: 23/27
```

## USDCHF.a  (SHORT, 2R, base stop 1.5ATR, hold 12h)

**[1] Cost stress**
```
 cost     n    win%   exp(R)   total   PF
  1.0x   207   53.1%   +0.128   +26.4  1.35
  1.5x   207   51.7%   +0.093   +19.2  1.24
  2.0x   207   50.7%   +0.058   +12.0  1.15
  3.0x   207   49.3%   -0.011    -2.4  0.97
```

**[2] Fill-delay stress**
```
 delay    n    win%   exp(R)   total   PF
 +0bar   207   53.1%   +0.128   +26.4  1.35
 +1bar   185   51.9%   +0.101   +18.7  1.34
 +2bar   178   51.7%   +0.070   +12.4  1.23
```

**[3] Parameter plateau** (expectancy R; want a green field, not one hotspot)
```
 stop1.0 hold12: thr2.0= -0.027  thr2.5= +0.046  thr3.0= +0.060
 stop1.0 hold24: thr2.0= -0.062  thr2.5= +0.024  thr3.0= -0.010
 stop1.0 hold48: thr2.0= -0.053  thr2.5= +0.031  thr3.0= +0.005
 stop1.5 hold12: thr2.0= +0.007  thr2.5= +0.128  thr3.0= +0.159
 stop1.5 hold24: thr2.0= -0.021  thr2.5= +0.112  thr3.0= +0.069
 stop1.5 hold48: thr2.0= -0.018  thr2.5= +0.136  thr3.0= +0.126
 stop2.0 hold12: thr2.0= -0.011  thr2.5= +0.085  thr3.0= +0.136
 stop2.0 hold24: thr2.0= -0.006  thr2.5= +0.082  thr3.0= +0.096
 stop2.0 hold48: thr2.0= +0.030  thr2.5= +0.153  thr3.0= +0.157
 -> positive cells: 19/27
```

## USDJPY.a  (LONG, 4R, base stop 1.5ATR, hold 24h)

**[1] Cost stress**
```
 cost     n    win%   exp(R)   total   PF
  1.0x   250   42.8%   +0.173   +43.3  1.29
  1.5x   250   42.4%   +0.135   +33.7  1.22
  2.0x   250   41.2%   +0.097   +24.2  1.15
  3.0x   250   40.4%   +0.021    +5.1  1.03
```

**[2] Fill-delay stress**
```
 delay    n    win%   exp(R)   total   PF
 +0bar   250   42.8%   +0.173   +43.3  1.29
 +1bar   246   41.1%   +0.148   +36.5  1.25
 +2bar   247   37.7%   +0.093   +22.9  1.15
```

**[3] Parameter plateau** (expectancy R; want a green field, not one hotspot)
```
 stop1.0 hold12: thr2= -0.145  thr3= +0.038  thr4= +0.049
 stop1.0 hold24: thr2= -0.001  thr3= +0.143  thr4= +0.058
 stop1.0 hold48: thr2= +0.043  thr3= +0.169  thr4= +0.154
 stop1.5 hold12: thr2= +0.030  thr3= +0.039  thr4= +0.049
 stop1.5 hold24: thr2= +0.173  thr3= +0.113  thr4= +0.221
 stop1.5 hold48: thr2= +0.157  thr3= +0.106  thr4= +0.119
 stop2.0 hold12: thr2= +0.036  thr3= +0.039  thr4= +0.065
 stop2.0 hold24: thr2= +0.169  thr3= +0.059  thr4= +0.201
 stop2.0 hold48: thr2= +0.211  thr3= +0.191  thr4= +0.254
 -> positive cells: 25/27
```
