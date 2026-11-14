/********************************************************************
* Description: xyzbh-kins.c
*   Fahrständer-/Konsolmaschine mit Schwenkkopf: X Y Z linear, B schwenkt
*   die Spindel um eine Achse parallel zu Y (LCNC-Cyclo-Maschine).
*   Aufbau mit switchkins (umschaltbar wie xyzac-trt-kins):
*     Typ 0/1: Identität (Achsen = Gelenke)  <->  TCP (Werkzeugspitze)
*   Mit sparm=identityfirst ist Typ 0 die Identität (Start ohne TCP),
*   umgeschaltet wird mit M428 (TCP ein) / M429 (TCP aus), siehe
*   configs/sim/cyclo/cyclo_4achs_xyzb.
*
*   Geometrie: L = pivot-length (Spindelnase bis B-Drehachse bei B=0)
*              + tool-length (aktive Werkzeuglänge, motion.tooloffset.z)
*   Werkzeugspitze relativ zum Gelenkpunkt:
*       x = jx + s * L * sin(b)
*       y = jy
*       z = jz + L * (1 - cos(b))
*   s = +1 (Standard) oder -1 (b-direction = -1, Drehsinn umkehren).
*   Bei B = 0 sind TCP und Identität gleich.
*
* License: GPL Version 2
********************************************************************/

#include <rtapi.h>
#include <rtapi_math.h>
#include <rtapi_string.h>
#include <hal.h>
#include <emcmotcfg.h>

#include <switchkins.h>
#include "userkfuncs.h"

static const kins_param_desc xyzbh_params[] = {
    { "pivot-length", KINS_PARAM_REAL, KINS_IN, 0, {.r=150.0} },
    { "tool-length",  KINS_PARAM_REAL, KINS_IN, 1, {.r=0.0} },
    { "b-direction",  KINS_PARAM_REAL, KINS_IN, 0, {.r=1.0} },
};
enum { P_PIVOT, P_TOOL, P_BDIR };

#define JX (p->joint_of_axis[0])
#define JY (p->joint_of_axis[1])
#define JZ (p->joint_of_axis[2])
#define JA (p->joint_of_axis[3])
#define JB (p->joint_of_axis[4])
#define JC (p->joint_of_axis[5])
#define JU (p->joint_of_axis[6])
#define JV (p->joint_of_axis[7])
#define JW (p->joint_of_axis[8])

static double bdir(const kins_params *p)
{
    return p->geometry[P_BDIR] < 0 ? -1.0 : 1.0;
}

static int xyzbh_forward(const kins_params *p, kins_scratch *s,
                         const double *joints, EmcPose *pos,
                         const KINEMATICS_FORWARD_FLAGS *fflags,
                         KINEMATICS_INVERSE_FLAGS *iflags)
{
    (void)s; (void)fflags; (void)iflags;
    const double L = p->geometry[P_PIVOT] + p->geometry[P_TOOL];
    const double b = joints[JB] * TO_RAD;

    pos->tran.x = joints[JX] + bdir(p) * L * sin(b);
    pos->tran.y = joints[JY];
    pos->tran.z = joints[JZ] + L * (1.0 - cos(b));
    pos->b = joints[JB];

    pos->a = (JA != -1) ? joints[JA] : 0;
    pos->c = (JC != -1) ? joints[JC] : 0;
    pos->u = (JU != -1) ? joints[JU] : 0;
    pos->v = (JV != -1) ? joints[JV] : 0;
    pos->w = (JW != -1) ? joints[JW] : 0;
    return 0;
}

static int xyzbh_inverse(const kins_params *p, kins_scratch *s,
                         const EmcPose *pos, double *joints,
                         const KINEMATICS_INVERSE_FLAGS *iflags,
                         KINEMATICS_FORWARD_FLAGS *fflags)
{
    (void)s; (void)iflags; (void)fflags;
    const double L = p->geometry[P_PIVOT] + p->geometry[P_TOOL];
    const double b = pos->b * TO_RAD;
    EmcPose P;

    P.tran.x = pos->tran.x - bdir(p) * L * sin(b);
    P.tran.y = pos->tran.y;
    P.tran.z = pos->tran.z - L * (1.0 - cos(b));
    P.b = pos->b;
    P.a = (JA != -1) ? pos->a : 0;
    P.c = (JC != -1) ? pos->c : 0;
    P.u = (JU != -1) ? pos->u : 0;
    P.v = (JV != -1) ? pos->v : 0;
    P.w = (JW != -1) ? pos->w : 0;
    return kinsPoseToMappedJoints(p, &P, joints);
}

static int xyzbh_jacobian(const kins_params *p, const double *joints,
                          const EmcPose *pos,
                          double jac[EMCMOT_MAX_JOINTS][EMCMOT_MAX_AXIS],
                          const KINEMATICS_INVERSE_FLAGS *iflags)
{
    (void)joints; (void)iflags;
    const double L = p->geometry[P_PIVOT] + p->geometry[P_TOOL];
    const double b = pos->b * TO_RAD;
    double dP[EMCMOT_MAX_AXIS][EMCMOT_MAX_AXIS];
    int a;

    memset(dP, 0, sizeof(dP));
    // P = pose - (s L sin b, 0, L (1 - cos b))
    dP[0][0] = 1;
    dP[0][4] = -bdir(p) * L * cos(b) * TO_RAD;
    dP[1][1] = 1;
    dP[2][2] = 1;
    dP[2][4] = -L * sin(b) * TO_RAD;
    for (a = 3; a < EMCMOT_MAX_AXIS; a++) { dP[a][a] = 1; }
    return kinsJacobianFromMappedAxesP(p, (const double (*)[EMCMOT_MAX_AXIS])dP, jac);
}

// Der Kopf trägt das Werkzeug, das Werkstück dreht sich nicht:
// Werkzeug-Frame = Drehung um Y um s*B (dritte Spalte = Werkzeugachse von der
// Spitze zum Halter).
static int xyzbh_tool_frame(const kins_params *p, const double *joints,
                            PmRotationMatrix *rot,
                            const KINEMATICS_FORWARD_FLAGS *fflags)
{
    (void)fflags;
    const double b = bdir(p) * joints[JB] * TO_RAD;
    const double sb = sin(b), cb = cos(b);

    rot->x.x =  cb;  rot->y.x = 0;  rot->z.x = -sb;
    rot->x.y =  0;   rot->y.y = 1;  rot->z.y =  0;
    rot->x.z =  sb;  rot->y.z = 0;  rot->z.z =  cb;
    return 0;
}

static const kins_ops xyzbh_ops = {
    .forward  = xyzbh_forward,
    .inverse  = xyzbh_inverse,
    .work     = kinsIdentityFrame,
    .tool     = xyzbh_tool_frame,
    .native   = &TOOL_FRAME_SPINDLE,
    .jacobian = xyzbh_jacobian,
    .primary  = 1,
};

int switchkinsSetup(kparms *kp,
                    KS *kset0, KS *kset1, KS *kset2,
                    KF *kfwd0, KF *kfwd1, KF *kfwd2,
                    KI *kinv0, KI *kinv1, KI *kinv2)
{
    (void)kset0; (void)kset1; (void)kset2;
    (void)kfwd0; (void)kfwd1; (void)kfwd2;
    (void)kinv0; (void)kinv1; (void)kinv2;
    kp->kinsname    = "xyzbh-kins"; // muss dem Dateinamen entsprechen
    kp->halprefix   = "xyzbh-kins";
    kp->required_coordinates = "xyzb";
    kp->allow_duplicates     = 1;
    kp->max_joints           = EMCMOT_MAX_JOINTS;
    kp->params               = xyzbh_params;
    kp->nparams              = sizeof(xyzbh_params) / sizeof(xyzbh_params[0]);

    if (kp->sparm && strstr(kp->sparm, "identityfirst")) {
        rtapi_print("\n!!! switchkins-type 0 is IDENTITY\n");
        switchkinsRegisterOps(0, &KINS_IDENTITY_OPS);
        switchkinsRegisterOps(1, &xyzbh_ops);
    } else {
        rtapi_print("\n!!! switchkins-type 0 is %s\n", kp->kinsname);
        switchkinsRegisterOps(0, &xyzbh_ops);
        switchkinsRegisterOps(1, &KINS_IDENTITY_OPS);
    }
    switchkinsRegisterOps(2, &USERK_OPS);
    return 0;
}
