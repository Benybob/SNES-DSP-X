// BRR encoder that knows what every value costs in bits. Enc IN.s16 OUT.brr lambda alpha gamma tables.txt PART_BLOCKS CAP
using System; using System.IO; using System.Collections.Generic; using System.Threading.Tasks; using System.Globalization;
class P { public int p1,p2,sh,md; public double J,D; public double[] e=new double[8],w=new double[8]; public P par; public byte[] v=new byte[16]; public int f,s,cb,vp; public double R,U; public int fp;
 public P C(){ var q=(P)MemberwiseClone(); q.e=(double[])e.Clone(); q.w=(double[])w.Clone(); q.v=(byte[])v.Clone(); return q; } }
class Enc {
 const int O=8; static double lam,al,gam; static int ncb; static double[][] single; static double[] pair=new double[9]; static double[] dsh=new double[33]; static double[,] mf; static int cap; [ThreadStatic] static double lm; public static int redo;
 static int Pr(int f,int a,int b){ switch(f){case 0:return 0;case 1:return a+(-a>>4);case 2:return a*2+(-3*a>>5)-b+(b>>4);default:return a*2+(-13*a>>6)-b+(3*b>>4);} }
 static void Main(string[] A){ var ci=CultureInfo.InvariantCulture;
  var raw=File.ReadAllBytes(A[0]); int N=raw.Length/2/64*64; var x=new int[N]; for(int i=0;i<N;i++) x[i]=BitConverter.ToInt16(raw,i*2)>>1;
  lam=double.Parse(A[2],ci); al=double.Parse(A[3],ci); gam=double.Parse(A[4],ci); int part=int.Parse(A[6]); cap=int.Parse(A[7]);
  var L=new List<double[]>(); foreach(var l in File.ReadAllLines(A[5])) if(l.Trim()!="") L.Add(Array.ConvertAll(l.Split(' '),s=>double.Parse(s,ci)));
  // lines: pair(9) | dsh(33) | modes ncb*4 | single tables (8 magnitudes, sign included) ...
  pair=L[0]; dsh=L[1]; ncb=L[2].Length/4; mf=new double[ncb,4]; for(int c=0;c<ncb;c++) for(int f=0;f<4;f++) mf[c,f]=L[2][c*4+f]; single=L.GetRange(3,L.Count-3).ToArray();
  int B=N/16; var o=new byte[B*9]; var modes=new byte[B]; int np=(B+part-1)/part;
  Parallel.For(0,np,new ParallelOptions{MaxDegreeOfParallelism=8},p=>Part(x,p*part,Math.Min(B,(p+1)*part),o,modes));
  File.WriteAllBytes(A[1],o); File.WriteAllBytes(A[1]+".md",modes); Console.WriteLine("units done again "+redo); }
 static void Lpc(int[] x,int c,double[] a){ int n=640,s=c-n/2; var r=new double[O+1]; var y=new double[n]; for(int i=0;i<n;i++){ int k=s+i; y[i]=(k<0||k>=x.Length?0:x[k])*(.54-.46*Math.Cos(2*Math.PI*i/(n-1))); }
  for(int k=0;k<=O;k++) for(int i=k;i<n;i++) r[k]+=y[i]*y[i-k]; r[0]=r[0]*1.001+200; var b=new double[O+1]; double E=r[0]; for(int i=0;i<=O;i++) a[i]=0; a[0]=1;
  for(int i=1;i<=O;i++){ double q=r[i]; for(int j=1;j<i;j++) q+=a[j]*r[i-j]; q=-q/E; Array.Copy(a,b,O+1); for(int j=1;j<i;j++) a[j]=b[j]+q*b[i-j]; a[i]=q; E*=1-q*q; } }
 static void Part(int[] x,int b0,int b1,byte[] o,byte[] modes){
  var S=new List<P>{new P{sh=8}}; var a=new double[O+1]; var g=new double[O+1]; double G=0; var beam=new P[8]; var hist=new List<P>();
  lm=1; List<P> S0=null; int again=-1;
  var xe=new double[8]; var xw=new double[8]; double pw=0;
  for(int b=b0;b<b1;b++){
   int U=(b-b0)&3; int cp=cap-(3-U)*30;
   if(U==0){ if(again!=b) lm=1; S0=new List<P>(); foreach(var q in S) S0.Add(q.C()); Lpc(x,b*16+32,a); double t=1; for(int i=0;i<=O;i++){ g[i]=a[i]*t; t*=gam; }
    // energy of the weighted signal around here
    double en=0; int n0=Math.Max(0,b*16-96),n1=Math.Min(x.Length,b*16+160); var h=new double[O]; var u=new double[O]; for(int i=n0;i<n1;i++){ double e=x[i],w=e; for(int k=0;k<O;k++) w+=a[k+1]*h[k]-g[k+1]*u[k]; for(int k=O-1;k>0;k--){h[k]=h[k-1];u[k]=u[k-1];} h[0]=e; u[0]=w; en+=w*w; }
    G=1/Math.Pow(en/(n1-n0)+30,al); foreach(var q in S) q.U=0; }
   var N=new List<P>();
   foreach(var q in S) for(int f=0;f<4;f++){ if(b==b0&&f>0) continue;
     int mx=0; { int p1=q.p1,p2=q.p2; for(int i=0;i<16;i++){ int t=x[b*16+i]; mx=Math.Max(mx,Math.Abs(t-Pr(f,p1,p2))); p2=p1; p1=t; } }
     int s0=0; while(s0<12&&(7<<s0>>1)<mx) s0++;
     int lo=Math.Max(0,s0-1),hi=Math.Min(12,s0+4); if(lo>q.sh+4) lo=hi=q.sh+4; if(hi<q.sh-3) lo=hi=q.sh-3; int tail=3*(b1-1-b); if(tail<12){ lo=Math.Min(Math.Max(lo,8-tail),8+tail); hi=Math.Max(Math.Min(hi,8+tail),lo); }
     for(int s=lo;s<=hi;s++) for(int cb=0;cb<ncb;cb++){
      var r=Block(x,b*16,q,f,s,cb,a,g,G,cp); if(r!=null) N.Add(r); } }
   N.Sort((m,n)=>m.J.CompareTo(n.J)); S=new List<P>(); foreach(var q in N){ bool dup=false; foreach(var z in S) if(z.p1==q.p1&&z.p2==q.p2&&z.sh==q.sh) dup=true; if(!dup) S.Add(q); if(S.Count==4) break; }
   if(S.Count==0){ lm*=2; if(lm>1e6) throw new Exception("no way "+b); System.Threading.Interlocked.Increment(ref redo); again=b-U; S=S0; b=again-1; continue; }   // a sudden loud spot: this unit again, fewer bits
   double j0=S[0].J; foreach(var q in S) q.J-=j0;
  }
  var z1=S[0]; for(int b=b1-1;b>=b0;b--){ o[b*9]=(byte)(z1.s<<4|z1.f<<2); for(int i=0;i<8;i++) o[b*9+1+i]=(byte)(z1.v[i*2]<<4|z1.v[i*2+1]); modes[b]=(byte)z1.cb; z1=z1.par; } }
 static P Block(int[] x,int at,P q,int f,int s,int cb,double[] a,double[] g,double G,int cap){
  double hd=dsh[16+s-q.sh]+mf[cb,f]; if(q.U+hd>cap) return null;
  var st=q.C(); st.par=q; st.f=f; st.s=s; st.cb=cb; st.sh=s; st.J+=lam*hd; st.U+=hd; int nb=1; var B=new P[4]; B[0]=st; var K=new double[16]; var KI=new int[16]; var KV=new int[16]; var KP=new int[16]; var KW=new double[16]; var KE=new double[16]; var KU=new double[16];
  int lim=cb==0?1:7; double[] T=cb==0?null:single[cb-1];
  for(int i=0;i<16;i++){ int nk=0; int t=x[at+i];
   for(int j=0;j<nb;j++){ var p=B[j]; int pr=Pr(f,p.p1,p.p2); double z=0; for(int k=0;k<O;k++) z+=a[k+1]*p.e[k]-g[k+1]*p.w[k];
    double want=t-pr-z*.0; double stp=(1<<s)*.5; int v0=(int)Math.Round((t-pr-z)/stp); if(v0>lim)v0=lim; if(v0<-lim)v0=-lim; int c1=v0==0?((t-pr-z)>0?1:-1):v0-Math.Sign(v0);
    for(int c=0;c<3;c++){ int v=c==0?v0:c==1?c1:0; if(c==2&&(v0==0||c1==0)) continue; if(v>lim||v<-lim) continue; int d=(v<<s)>>1; int r=pr+d; if(r>16383||r<-16384) continue;
     double e=r-t,w=e+z; double R=cb==0?((i&1)==0?0:pair[(p.vp+1)*3+v+1]):T[Math.Abs(v)]; double J=p.J+G*w*w+lam*lm*R; if(p.U+R>cap) continue;
     // insert, best three
     int m=nk<3?nk++:2; if(m==2&&nk==3&&K[2]!=0&&KI[2]>=0&&m<nk&&J>=K[2]&&full(nk,K,2)) continue; while(m>0&&K[m-1]>J){ K[m]=K[m-1];KI[m]=KI[m-1];KV[m]=KV[m-1];KP[m]=KP[m-1];KW[m]=KW[m-1];KE[m]=KE[m-1];KU[m]=KU[m-1]; m--; }
     K[m]=J;KI[m]=j;KV[m]=v;KP[m]=r;KW[m]=w;KE[m]=e;KU[m]=p.U+R; } }
   if(nk==0) return null; var Z=new P[4]; var used=new bool[4];
   for(int m=0;m<nk;m++){ P p=B[KI[m]]; bool last=true; for(int y=m+1;y<nk;y++) if(KI[y]==KI[m]) last=false; if(!last) p=p.C(); Z[m]=p; p.U=KU[m]; p.J=K[m]; p.p2=p.p1; p.p1=KP[m]; for(int k=O-1;k>0;k--){p.e[k]=p.e[k-1];p.w[k]=p.w[k-1];} p.e[0]=KE[m]; p.w[0]=KW[m]; p.v[i]=(byte)(KV[m]&15); p.vp=KV[m]; }
   nb=nk; B=Z; for(int m=0;m<16;m++) K[m]=0; }
  return B[0]; }
 static bool full(int nk,double[] K,int m){ return true; }
}
