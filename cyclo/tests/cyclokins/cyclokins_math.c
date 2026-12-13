/* Standalone-Test der Mathematik von cyclokins.c (ohne HAL/RT). */
#include <stdio.h>
#include <stdlib.h>
#include "kins_module.h"
#include <rtapi.h>
void rtapi_print(const char *f, ...) { (void)f; }
void rtapi_print_msg(msg_level_t l, const char *f, ...) { (void)l; (void)f; }
const kins_ops KINS_IDENTITY_OPS;
const kins_ops USERK_OPS;
const PmRotationMatrix TOOL_FRAME_SPINDLE = {{1,0,0},{0,1,0},{0,0,1}};
int switchkinsRegisterOps(int t, const kins_ops *o) { (void)t; (void)o; return 0; }
int kinsPoseToMappedJoints(const kins_params *p, const EmcPose *pos, double *j)
{
    double v[9] = {pos->tran.x, pos->tran.y, pos->tran.z, pos->a, pos->b, pos->c, pos->u, pos->v, pos->w};
    for (int i = 0; i < 9; i++) if (p->joint_of_axis[i] >= 0) j[p->joint_of_axis[i]] = v[i];
    return 0;
}
#include "cyclokins.c"   /* src/emc/kinematics (Include-Pfad) */
/* stdin: 29 Parameter, dann Zeilen "f j0..j5" oder "i x y z a b c" */
int main(void)
{
    kins_params p; memset(&p, 0, sizeof(p));
    for (int i = 0; i < 9; i++) p.joint_of_axis[i] = i < 6 ? i : -1;
    for (int i = 0; i < 29; i++) if (scanf("%lf", &p.geometry[i]) != 1) return 1;
    p.tool.tran.z = p.geometry[0];
    char c;
    double v[6];
    while (scanf(" %c %lf %lf %lf %lf %lf %lf", &c, v, v+1, v+2, v+3, v+4, v+5) == 7) {
        if (c == 'f') {
            EmcPose pos; cyclo_forward(&p, NULL, v, &pos, NULL, NULL);
            printf("%.12f %.12f %.12f %.12f %.12f %.12f\n", pos.tran.x, pos.tran.y, pos.tran.z, pos.a, pos.b, pos.c);
        } else if (c == 'i') {
            EmcPose pos = {{v[0], v[1], v[2]}, v[3], v[4], v[5], 0, 0, 0}; double j[9] = {0};
            cyclo_inverse(&p, NULL, &pos, j, NULL, NULL);
            printf("%.12f %.12f %.12f %.12f %.12f %.12f\n", j[0], j[1], j[2], j[3], j[4], j[5]);
        } else {
            PmRotationMatrix w, t; cyclo_work_frame(&p, v, &w, NULL); cyclo_tool_frame(&p, v, &t, NULL);
            printf("%.12f %.12f %.12f %.12f %.12f %.12f\n", w.z.x, w.z.y, w.z.z, t.z.x, t.z.y, t.z.z);
        }
    }
    return 0;
}
